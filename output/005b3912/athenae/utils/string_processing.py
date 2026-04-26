def reverse_string(text: str) -> str:
    """
    Reverses the order of characters in a string.

    Args:
        text (str): The string to be reversed.

    Returns:
        str: The reversed string.

    Raises:
        TypeError: If the input is not a string.

    Complexity:
        Time: O(n) where n is the length of the string.
        Space: O(n) for the creation of the new string.
    """
    if not isinstance(text, str):
        raise TypeError(f"Expected str, got {type(text).__name__}")
    return text[::-1]
