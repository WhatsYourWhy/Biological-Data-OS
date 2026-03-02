from app.rules.validations import apply_validations


def test_apply_validations_rejects_boolean_values_for_numeric_field() -> None:
    result = apply_validations({"analyte": "crp", "value": True, "unit": "mg/L"})

    assert result["is_valid"] is False
    assert "value_not_numeric" in result["validation_issues"]
