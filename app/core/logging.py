import logging


class _RedactOAuthQuery(logging.Filter):
    """Uvicorn's access log includes query strings; drop them for OAuth callbacks (code/state)."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) == 5 and "/auth/github/callback" in str(args[2]):
            record.args = (args[0], args[1], str(args[2]).split("?")[0], args[3], args[4])
        return True


def setup_logging(debug: bool) -> None:
    # Never log request bodies, resume text or tokens anywhere in the app.
    logging.basicConfig(level=logging.DEBUG if debug else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s %(message)s")
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, _RedactOAuthQuery) for f in access.filters):
        access.addFilter(_RedactOAuthQuery())
