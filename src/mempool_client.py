import json
from dataclasses import dataclass
from typing import Generic, List, Tuple, TypeVar, Union

import httpx

T = TypeVar('T')
E = TypeVar('E')


@dataclass
class Ok(Generic[T]):
    value: T


@dataclass
class Err(Generic[E]):
    error: E


Result = Union[Ok[T], Err[E]]


@dataclass
class MempoolStatistics:
    count: int
    vsize: int
    total_fee: int
    fee_histogram: List[Tuple[float, int]]


class MempoolClient:
    def __init__(self):
        pass

    def get_statistics(self) -> Result[MempoolStatistics, Exception]:
        """
        Fetches mempool statistics from the API.

        Returns:
            Result[MempoolStatistics, Exception]: Ok(MempoolStatistics) on success,
                                                  Err(Exception) on failure

        Possible errors:
            httpx.RequestError: Network/connection issues
            httpx.HTTPStatusError: Non-200 status code
            ValueError: JSON parsing or data format issues
            KeyError: Missing required fields
        """
        try:
            r = httpx.get("https://mempool.space/api/mempool", timeout=30.0)
        except httpx.RequestError as e:
            return Err(e)

        if r.status_code != 200:
            return Err(httpx.HTTPStatusError(
                f"HTTP error {r.status_code}: {r.text}", request=r.request, response=r
            ))

        try:
            data = json.loads(r.content)
        except json.JSONDecodeError as e:
            return Err(ValueError(f"Failed to parse JSON response: {e}"))

        try:
            # Validate and parse fee_histogram
            fee_histogram = []
            for item in data.get("fee_histogram", []):
                if not isinstance(item, (list, tuple)) or len(item) != 2:
                    return Err(ValueError(f"Invalid fee_histogram item format: {item}"))
                fee_rate, count = item
                fee_histogram.append((float(fee_rate), int(count)))

            return Ok(MempoolStatistics(
                count=int(data["count"]),
                vsize=int(data["vsize"]),
                total_fee=int(data["total_fee"]),
                fee_histogram=fee_histogram,
            ))

        except KeyError as e:
            return Err(KeyError(f"Missing required field in response: {e}"))
        except (TypeError, ValueError) as e:
            return Err(ValueError(f"Invalid data format in response: {e}"))
