"""JCC test gateway client (JCC_MODE=test): the real REST calls on gateway-test.jcc.com.cy.

Needs the free sandbox merchant account (an API user, `<merchant>-api`, and its password in
JCC_USERNAME / JCC_PASSWORD). Not exercised in the hackathon build: nobody has signed up yet, so
the demo runs on MockJccGateway. The calls follow the public REST guide: form-encoded POSTs to
`<method>.do`, credentials as `userName` / `password`, amounts in cents, currency 978.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.integrations.jcc.base import (
    EUR,
    JccError,
    JccGateway,
    OrderStatusResponse,
    RegisterResponse,
    SimpleResponse,
)

TIMEOUT_S = 15.0


class JccTestGateway(JccGateway):
    metrics_mode = "live"  # pyxis_integration_calls{mode=...} (app/metrics.py)
    mode = "test"

    def __init__(self, base_url: str, username: str, password: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.username = username
        self.password = password

    async def _call(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        if not (self.username and self.password):
            raise JccError("-1", "JCC_USERNAME and JCC_PASSWORD are not set")
        form = {"userName": self.username, "password": self.password}
        form.update({k: str(v) for k, v in params.items() if v is not None and v != ""})
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT_S) as client:
                res = await client.post(f"{self.base_url}/{method}", data=form)
        except httpx.HTTPError as e:
            raise JccError("-1", f"JCC test gateway unreachable ({type(e).__name__})") from e
        if res.status_code != 200:
            raise JccError("-1", f"JCC test gateway answered HTTP {res.status_code}")
        data = res.json()
        code = str(data.get("errorCode", "0"))
        if code != "0":
            raise JccError(code, str(data.get("errorMessage", "")))
        return data

    async def register(
        self,
        order_number: str,
        amount_cents: int,
        currency: int = EUR,
        return_url: str = "",
        description: str = "",
        language: str = "en",
        dynamic_callback_url: str | None = None,
    ) -> RegisterResponse:
        data = await self._call(
            "register.do",
            {
                "orderNumber": order_number,
                "amount": amount_cents,
                "currency": currency,
                "returnUrl": return_url,
                "description": description,
                "language": language,
                "dynamicCallbackUrl": dynamic_callback_url,
            },
        )
        return RegisterResponse.model_validate(data)

    async def status(self, order_id: str) -> OrderStatusResponse:
        data = await self._call("getOrderStatusExtended.do", {"orderId": order_id})
        return OrderStatusResponse.model_validate(data)

    async def refund(self, order_id: str, amount_cents: int) -> SimpleResponse:
        data = await self._call("refund.do", {"orderId": order_id, "amount": amount_cents})
        return SimpleResponse.model_validate(data)
