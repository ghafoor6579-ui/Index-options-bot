
import os
import requests


class INDstocksMarketData:
    BASE_URL = "https://api.indstocks.com"

    def __init__(self, token=None):
        self.token = token or os.getenv("INDSTOCKS_TOKEN")

        if not self.token:
            raise ValueError("INDstocks API token missing")

        self.headers = {
            "Authorization": self.token
        }

    def get_quotes(self, scrip_codes):
        if not scrip_codes:
            raise ValueError("No instrument codes provided")

        url = f"{self.BASE_URL}/market/quotes/full"

        response = requests.get(
            url,
            headers=self.headers,
            params={
                "scrip-codes": ",".join(scrip_codes)
            },
            timeout=15
        )

        response.raise_for_status()
        result = response.json()

        if result.get("status") != "success":
            raise RuntimeError("Market data request failed")

        return result["data"]
