# Vision input contract

Image worker user content may contain text and image_url parts. An image part is allowed only when its Attachment belongs to the current conversation and source user message and the media helper confirms it is available. Convert using llm_user_parts; never embed bytes. Unavailable or out-of-scope input is omitted and reported as a warning.
