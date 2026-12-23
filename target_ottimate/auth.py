"""Authentication for Ottimate."""

import requests
from hotglue_etl_exceptions import InvalidCredentialsError
from hotglue_singer_sdk.helpers._util import utc_now
from hotglue_singer_sdk.target_sdk.auth import OAuthAuthenticator


class OttimateAuthenticator(OAuthAuthenticator):
    """OAuth2 client-credentials authenticator for Ottimate.

    Tokens come from client credentials alone, so they are always requested
    directly rather than through the Hotglue access-token API. Ottimate also
    requires the account's ``X-API-Key`` header on the token request and every
    API request.
    """

    @property
    def auth_headers(self) -> dict:
        """Return the bearer token and API key headers, fetching a token if needed."""
        if not self.is_token_valid():
            self.update_access_token()
        return {
            "Authorization": f"Bearer {self.access_token}",
            "X-API-Key": self._config["api_key"],
        }

    def update_access_token(self) -> None:
        """Request a client-credentials token directly from Ottimate."""
        request_time = utc_now()
        response = requests.post(
            self._auth_endpoint,
            data={
                "grant_type": "client_credentials",
                "client_id": self._config["client_id"],
                "client_secret": self._config["client_secret"],
                "scope": "accounts.can_access_dashboard",
            },
            headers={"X-API-Key": self._config["api_key"]},
            timeout=60,
        )
        if not response.ok:
            raise InvalidCredentialsError(
                f"Failed Ottimate OAuth login ({response.status_code}): {response.text}"
            )
        token = response.json()
        self.access_token = token["access_token"]
        self.expires_in = int(token.get("expires_in") or 3600) + int(request_time.timestamp())
        self.last_refreshed = request_time
