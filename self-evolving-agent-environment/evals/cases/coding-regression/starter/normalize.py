def normalize_labels(values):
    """Normalize string labels, preserve first occurrence; reject non-string input items."""
    result = []
    for value in values:
        if not isinstance(value, str):
            raise TypeError("labels must be strings")
        label = value.strip().lower()
        if label not in result:
            result.append(label)
    return result
