from app import main


def test_invalid_request_reports_actionable_error_without_artifact_advice(capsys):
    assert main.main(["--subject", ""]) == 2
    error = capsys.readouterr().err
    assert "Invalid painting request: Subject must be nonblank text." in error
    assert "inspect local artifacts" not in error
