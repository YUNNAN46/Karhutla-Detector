from unittest.mock import patch, MagicMock
from app.sheet_logger import log_to_sheet


def test_log_appends_row_with_correct_fields():
    with patch('app.sheet_logger.Credentials') as MockCreds, \
         patch('app.sheet_logger.gspread.authorize') as mock_auth:

        mock_sheet = MagicMock()
        mock_auth.return_value.open_by_key.return_value.sheet1 = mock_sheet

        log_to_sheet('sheet_id', 'creds.json', -0.52, 111.34, 67.3, 32.0, 28.0, "HIGH")

        mock_sheet.append_row.assert_called_once()
        row = mock_sheet.append_row.call_args[0][0]
        assert -0.52 in row
        assert 111.34 in row
        assert "HIGH" in row
        assert any("maps.google.com" in str(v) for v in row)


def test_log_opens_correct_sheet():
    with patch('app.sheet_logger.Credentials'), \
         patch('app.sheet_logger.gspread.authorize') as mock_auth:

        mock_client = MagicMock()
        mock_auth.return_value = mock_client

        log_to_sheet('my_sheet_id', 'creds.json', 0.5, 110.0, 10.0, 50.0, 15.0, "LOW")

        mock_client.open_by_key.assert_called_once_with('my_sheet_id')
