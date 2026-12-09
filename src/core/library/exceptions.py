class ExampleNotFoundError(LookupError):
    def __init__(self, example_id: str) -> None:
        self.example_id = example_id
        super().__init__(f"Пример '{example_id}' не найден")


class ExampleCatalogError(ValueError):
    pass
