"""Domain exceptions for resume processing."""


class ResumeProcessingError(Exception):
    """Base error for resume upload / parse pipeline."""

    def __init__(self, message: str, code: str = "resume_processing_error"):
        self.message = message
        self.code = code
        super().__init__(message)


class UnsupportedFileTypeError(ResumeProcessingError):
    def __init__(self, message: str = "Unsupported file type"):
        super().__init__(message, code="unsupported_file_type")


class FileTooLargeError(ResumeProcessingError):
    def __init__(self, message: str = "File exceeds maximum upload size"):
        super().__init__(message, code="file_too_large")


class CorruptedFileError(ResumeProcessingError):
    def __init__(self, message: str = "Unable to parse file — file may be corrupted"):
        super().__init__(message, code="corrupted_file")
