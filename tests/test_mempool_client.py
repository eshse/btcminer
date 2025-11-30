import json
from unittest.mock import patch, Mock
import httpx
import pytest
from src.mempool_client import MempoolClient, Ok, Err


class TestMempoolClient:
    client = MempoolClient()

    @patch('httpx.get')
    def test_mempool_client_can_retrieve_stats(self, mock_get):
        # Mock successful response with realistic mempool data
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = json.dumps({
            "count": 29667,
            "vsize": 19912440,
            "total_fee": 5393757,
            "fee_histogram": [
                [5.0328946, 50019],
                [3.1748252, 52285],
                [2.500806, 52568],
                [2.1611438, 57563],
                [2.0191693, 50627],
                [1.9927536, 50182],
                [1.2772585, 50027],
                [1.0000525, 74782],
                [0.20179372, 67299],
                [0.15865384, 260000],
                [0.14, 288350],
                [0.112, 1842337],
                [0.104, 389831],
                [0.0, 1954]
            ]
        }).encode()
        mock_get.return_value = mock_response
        
        result = self.client.get_statistics()
        
        match result:
            case Ok(value=stats):
                assert stats.count == 29667
                assert stats.vsize == 19912440
                assert stats.total_fee == 5393757
                assert isinstance(stats.fee_histogram, list)
                assert len(stats.fee_histogram) == 14
                # Check first and last histogram entries
                assert stats.fee_histogram[0] == (5.0328946, 50019)
                assert stats.fee_histogram[-1] == (0.0, 1954)
            case Err(error=e):
                assert False, f"Expected Ok, got Err: {e}"
    
    @patch('httpx.get')
    def test_network_failure(self, mock_get):
        mock_get.side_effect = httpx.RequestError("Connection failed")
        result = self.client.get_statistics()
        
        match result:
            case Err(error=e) if isinstance(e, httpx.RequestError):
                assert str(e) == "Connection failed"
            case _:
                assert False, f"Expected Err with RequestError, got {result}"
    
    @patch('httpx.get')
    def test_http_error_status(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        mock_response.request = Mock()
        mock_get.return_value = mock_response
        
        result = self.client.get_statistics()
        
        match result:
            case Err(error=e) if isinstance(e, httpx.HTTPStatusError):
                assert "HTTP error 500" in str(e)
            case _:
                assert False, f"Expected Err with HTTPStatusError, got {result}"
    
    @patch('httpx.get')
    def test_invalid_json_response(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.content = b"not valid json {{"
        mock_get.return_value = mock_response
        
        result = self.client.get_statistics()
        
        match result:
            case Err(error=e) if isinstance(e, ValueError):
                assert "Failed to parse JSON response" in str(e)
            case _:
                assert False, f"Expected Err with ValueError for JSON parse, got {result}"
    
    @patch('httpx.get')
    def test_missing_required_fields(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 200
        # Missing 'count' field
        mock_response.content = json.dumps({
            "vsize": 19912440,
            "total_fee": 5393757,
            "fee_histogram": [[5.03, 50019]]
        }).encode()
        mock_get.return_value = mock_response
        
        result = self.client.get_statistics()
        
        match result:
            case Err(error=e) if isinstance(e, KeyError):
                assert "Missing required field" in str(e)
            case _:
                assert False, f"Expected Err with KeyError, got {result}"
    
    @patch('httpx.get')
    def test_invalid_data_types(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 200
        # count as string instead of int
        mock_response.content = json.dumps({
            "count": "not_a_number",
            "vsize": 19912440,
            "total_fee": 5393757,
            "fee_histogram": [[5.03, 50019]]
        }).encode()
        mock_get.return_value = mock_response
        
        result = self.client.get_statistics()
        
        match result:
            case Err(error=e) if isinstance(e, ValueError):
                assert "Invalid data format" in str(e)
            case _:
                assert False, f"Expected Err with ValueError for type conversion, got {result}"
    
    @patch('httpx.get')
    def test_invalid_fee_histogram_format(self, mock_get):
        mock_response = Mock()
        mock_response.status_code = 200
        # fee_histogram with wrong structure (not pairs)
        mock_response.content = json.dumps({
            "count": 29667,
            "vsize": 19912440,
            "total_fee": 5393757,
            "fee_histogram": [[5.03, 50019, "extra"], [3.17]]  # Invalid entries
        }).encode()
        mock_get.return_value = mock_response
        
        result = self.client.get_statistics()
        
        match result:
            case Err(error=e) if isinstance(e, ValueError):
                assert "Invalid fee_histogram item format" in str(e)
            case _:
                assert False, f"Expected Err with ValueError for histogram format, got {result}"
    
    @pytest.mark.integration
    def test_validate_mocks_against_real_api(self):
        """
        Integration test that validates mocked data structure against real API.
        Skips if API is unavailable.
        """
        
        result = self.client.get_statistics()
        
        match result:
            case Ok(value=stats):
                # Validate structure matches our expectations
                assert isinstance(stats.count, int)
                assert isinstance(stats.vsize, int) 
                assert isinstance(stats.total_fee, int)
                assert isinstance(stats.fee_histogram, list)
                
                # Validate fee_histogram structure
                assert len(stats.fee_histogram) > 0
                for fee_rate, tx_count in stats.fee_histogram:
                    assert isinstance(fee_rate, float)
                    assert isinstance(tx_count, int)
                    assert fee_rate >= 0
                    assert tx_count >= 0
                
                # Validate reasonable ranges
                assert stats.count > 0
                assert stats.vsize > 0
                assert stats.total_fee >= 0
                
            case Err(error=e):
                # Skip test if API is unavailable
                if isinstance(e, (httpx.RequestError, httpx.HTTPStatusError)):
                    pytest.skip(f"API unavailable: {e}")
                else:
                    # Re-raise unexpected errors
                    raise e
