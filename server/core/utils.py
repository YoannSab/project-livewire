import re

def remove_markdown(text: str) -> str:
    # Remove images: ![alt](url)
    text = re.sub(r'!\[.*?\]\(.*?\)', '', text)

    # Remove links but keep text: [text](url) → text
    text = re.sub(r'\[(.*?)\]\(.*?\)', r'\1', text)

    # Remove bold/italic (**text**, *text*, __text__, _text_)
    text = re.sub(r'(\*\*|__)(.*?)\1', r'\2', text)
    text = re.sub(r'(\*|_)(.*?)\1', r'\2', text)

    # Remove inline code: `code`
    text = re.sub(r'`([^`]*)`', r'\1', text)

    # Remove blockquotes: > text
    text = re.sub(r'^>\s?', '', text, flags=re.MULTILINE)

    # Remove headings: # Header
    text = re.sub(r'^\s{0,3}#{1,6}\s*', '', text, flags=re.MULTILINE)

    # Remove horizontal rules: --- or ***
    text = re.sub(r'^(-{3,}|_{3,}|\*{3,})$', '', text, flags=re.MULTILINE)

    # Remove unordered list markers: -, *, +
    text = re.sub(r'^\s*([-*+]|\d+\.)\s+', '', text, flags=re.MULTILINE)

    return text.strip()
