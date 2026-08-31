from pydantic import BaseModel, Field, model_validator
from datetime import date
from typing import Literal, Optional


class AnaliseRequest(BaseModel):
    empresa: str = Field(..., min_length=1, max_length=200)
    simbolo: str = Field(..., pattern=r'^[A-Z0-9]{1,10}$')
    data_inicio: date
    data_fim: date
    tipo_analise: Literal["fundamentalista",
                          "tecnica", "completa"] = "completa"

    @model_validator(mode='after')
    def validate_dates(self) -> "AnaliseRequest":
        today = date.today()
        if self.data_inicio > today:
            raise ValueError("data_inicio não pode ser no futuro")
        if self.data_inicio > self.data_fim:
            raise ValueError("data_inicio deve ser anterior a data_fim")
        if (self.data_fim - self.data_inicio).days > 1825:
            raise ValueError("Intervalo de datas não pode exceder 5 anos")
        return self


class WebhookAnaliseRequest(BaseModel):
    empresa: str = Field(..., min_length=1, max_length=200)
    simbolo: str = Field(..., pattern=r'^[A-Z0-9]{1,10}$')
    data_inicio: date
    data_fim: date
    tipo_analise: Literal["fundamentalista",
                          "tecnica", "completa"] = "completa"

    @model_validator(mode='after')
    def validate_dates(self) -> "WebhookAnaliseRequest":
        today = date.today()
        if self.data_inicio > today:
            raise ValueError("data_inicio não pode ser no futuro")
        if self.data_inicio > self.data_fim:
            raise ValueError("data_inicio deve ser anterior a data_fim")
        if (self.data_fim - self.data_inicio).days > 1825:
            raise ValueError("Intervalo de datas não pode exceder 5 anos")
        return self
