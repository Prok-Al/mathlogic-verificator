---
inclusion: always
---

# Code Documentation Guidelines

## Comments
- DO NOT add inline comments or block comments to code
- DO NOT remove existing comments from the codebase
- Let the code be self-documenting through clear naming and structure

## Docstrings
- ALWAYS write docstrings in English
- ALWAYS use Google style format for docstrings
- Add docstrings for complex functions and classes where the purpose is not immediately clear from the name
- DO NOT add docstrings for simple, self-explanatory functions/classes or modules

### Google Style Docstring Example
```python
def process_user_data(
    user_id: str,
    data: dict[str, Any],
    validate: bool = True,
    timeout: int | None = None
) -> ProcessResult:
    """Process and validate user data before storing.

    Performs validation, transformation, and persistence of user data.
    Handles timeout scenarios and validation errors gracefully.

    Args:
        user_id (str): Unique identifier for the user.
        data (dict[str, Any]): Raw user data to process.
        validate (bool, optional): Whether to validate data. Defaults to True.
        timeout (int | None, optional): Operation timeout in seconds. Defaults to None.

    Returns:
        ProcessResult: Object containing processing status and metadata.

    Raises:
        ValueError: If user_id is empty or data is invalid.
        TimeoutError: If operation exceeds specified timeout.
    """
```

## Documentation Files
- DO NOT create markdown documentation files (.md) unless explicitly requested by the user
- Exceptions: `spikes/RESULTS.md` and files under `docs/` when the user's task requires them
- Focus on code implementation rather than external documentation

## Language programs (.vrf)
- Example programs in `examples/` MUST start with a `//` comment header describing the function and, for broken versions, what is broken and the expected counterexample
- These comments are written in Russian
