"""
Validate YAML front-matter stored in Markdown files against a JSON Schema.
"""

from pathlib import Path
import argparse as ArgumentParserLib
import json
import sys as PythonSystem
from jsonschema import Draft7Validator
import frontmatter

FILE_JSON_SCHEMA_OPEN_MODE_READ_ONLY = "r"

def is_empty(foo) -> bool:
    return not foo

class SetupData:
    def __init__(self, schema_path: Path, file_matcher: str):
        self.schema_path = schema_path
        self.file_matcher = file_matcher

def load_setup_data() -> SetupData:
    parser = ArgumentParserLib.ArgumentParser(
        description="Validate Markdown front matter stored in Markdown files against a JSON Schema."
    )
    parser.add_argument(
        "--schema",
        "-s",
        required=True,
        help="Path to the JSON Schema file",
    )
    parser.add_argument(
        "--pattern",
        "-p",
        required=True,
        help="Glob pattern for Markdown files to check (example: **/*.md)",
    )
    args = parser.parse_args()
    return SetupData(
        schema_path=Path(args.schema),
        file_matcher=args.pattern,
    )

def load_schema(setup_data: SetupData) -> dict:
    try:
        with setup_data.schema_path.open(FILE_JSON_SCHEMA_OPEN_MODE_READ_ONLY, encoding="utf-8") as schema_file:
            return json.load(schema_file)
    except FileNotFoundError as error:
        raise RuntimeError(f"❌ Schema file not found: {setup_data.schema_path}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError(f"❌ Invalid JSON in schema ({setup_data.schema_path})") from error
    except PermissionError as error:
        raise RuntimeError(f"❌ No permission to view the file provided ({setup_data.schema_path})") from error
    except IsADirectoryError as error:
        raise RuntimeError(f"❌ The path provided is a directory ({setup_data.schema_path})") from error
    except UnicodeDecodeError as error:
        raise RuntimeError(f"❌ The encoding provided is incorrect ({setup_data.schema_path})") from error

def extract_front_matter(markdown_path: Path) -> dict | None:
    try:
        if hasattr(frontmatter, "load"):
            post = frontmatter.load(markdown_path)
            metadata = getattr(post, "metadata", None)
        elif hasattr(frontmatter, "Frontmatter"):
            parser = frontmatter.Frontmatter
            parsed = parser.read_file(markdown_path)
            metadata = (
                            parsed.get("attributes") or
                            parsed.get("metadata") or
                            None
                        )
        else:
            raise RuntimeError("Unsupported frontmatter module API")
        return metadata
    except FileNotFoundError as error:
        raise RuntimeError(f"❌ Markdown file not found: {markdown_path}") from error
    except PermissionError as error:
        raise RuntimeError(f"❌ No permission to view the file provided ({markdown_path})") from error
    except IsADirectoryError as error:
        raise RuntimeError(f"❌ The path provided is a directory ({markdown_path})") from error

def validate_front_matter(schema_validator: Draft7Validator, front_matter: dict, file_path: Path) -> list[str]:
    error_messages = []
    for error in sorted(schema_validator.iter_errors(front_matter), key=str):
        error_location = "/".join(str(segment) for segment in error.path) or "(root)"
        error_messages.append(f"❌ {file_path}: {error_location} {error.message}")
    return error_messages

def main() -> None:
    setup_data = load_setup_data()
    try:
        json_schema = load_schema(setup_data)
    except Exception as error:
        print(f"❌ Error loading schema:\n{error}")
        PythonSystem.exit(1)
    json_schema_validator = Draft7Validator(json_schema)

    markdown_paths = Path(".").rglob(setup_data.file_matcher)

    total_files_scanned = 0
    files_with_front_matter = 0
    files_with_invalid_front_matter = 0
    files_with_missing_front_matter = 0
    files_with_errors_checking_front_matter = 0

    all_errors: list[str] = []

    for markdown_path in markdown_paths:
        total_files_scanned += 1
        try:
            front_matter = extract_front_matter(markdown_path)
        except Exception as error:
            files_with_errors_checking_front_matter += 1
            all_errors.append(f"{error}")
            continue

        if front_matter is None:
            files_with_missing_front_matter += 1
            all_errors.append(f"❌ {markdown_path} has no front matter")
            continue

        if not isinstance(front_matter, dict):
            files_with_invalid_front_matter += 1
            all_errors.append(f"❌ {markdown_path}: front matter must be a mapping/object, got {type(front_matter).__name__}")
            continue

        files_with_front_matter += 1
        errors = validate_front_matter(json_schema_validator, front_matter, markdown_path)
        if not is_empty(errors):
            files_with_invalid_front_matter += 1
            all_errors.extend(errors)

    if not is_empty(all_errors):
        print("\n".join(f"❌ {e}" for e in all_errors))
        print(f"\n❗files checked: {total_files_scanned}")
        print(f"\n❗files with front matter: {files_with_front_matter}.")
        print(f"\n❌ files with invalid front matter: {files_with_invalid_front_matter}")
        print(f"\n❌ files with missing front matter: {files_with_missing_front_matter}")
        print(f"\n❌ files with errors checking front matter: {files_with_errors_checking_front_matter}")
        PythonSystem.exit(1)
    else:
        print(f"✅ {total_files_scanned} files validated successfully.")

if __name__ == "__main__":
    main()
