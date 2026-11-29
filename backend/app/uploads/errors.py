class UploadError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        self.status = status
        self.code = code
        self.message = message
        super().__init__(code)


def invalid(
    message: str = "Document is corrupted or unsupported. Upload a valid PDF or DOCX.",
) -> UploadError:
    return UploadError(422, "DOCUMENT_VALIDATION_FAILED", message)


def too_large() -> UploadError:
    return UploadError(413, "FILE_TOO_LARGE", "Resume exceeds the configured file size limit.")
