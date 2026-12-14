from datetime import datetime

from pydantic import BaseModel, model_validator


class Registration(BaseModel):
    lei: str
    lastUpdateDate: datetime
    nextRenewalDate: datetime

    @model_validator(mode="after")
    def effective_not_after_expiry(self) -> "Registration":
        if self.lastUpdateDate > self.nextRenewalDate:
            raise ValueError("lastUpdateDate is later than nextRenewalDate")
        return self
