from core.lang.models import Program


class ParserService:
    def parse(self, source: str) -> Program:
        """Parse program source text into an AST.

        Raises:
            ParseError: If the source is not a valid program.
        """
        raise NotImplementedError
