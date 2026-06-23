from pydantic import BaseModel


class Measure(BaseModel):
    name: str
    type: str
    sql: str
