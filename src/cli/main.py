import typer

app = typer.Typer(
    name="verificator",
    help="Верификатор программ на основе логики Хоара.",
    no_args_is_help=True,
)


@app.callback()
def root() -> None:
    """Hoare-logic program verifier command line interface."""


def main() -> None:
    app()


if __name__ == "__main__":
    main()
