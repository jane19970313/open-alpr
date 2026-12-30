from open_alpr.anpr.validation import validate_plate


def test_belarus_standard_plate_is_valid():
    result = validate_plate("5379MX4", "Belarus")
    assert result.status == "valid"
    assert result.rule_name == "belarus_standard"


def test_belarus_plate_with_wrong_shape_is_invalid():
    result = validate_plate("AP48955", "Belarus")
    assert result.status == "invalid"
    assert result.reason == "plate_format_mismatch"


def test_monaco_four_digit_plate_is_valid():
    result = validate_plate("3066", "Monaco")
    assert result.status == "valid"


def test_unknown_country_is_not_marked_invalid():
    result = validate_plate("ABC123", "Iceland")
    assert result.status == "unknown"
    assert result.reason == "country_rule_not_supported"


def test_missing_country_is_unknown():
    result = validate_plate("ABC123", None)
    assert result.status == "unknown"
    assert result.reason == "missing_plate_or_country"


def test_spaces_and_hyphens_are_ignored_for_syntax():
    result = validate_plate("5379 MX-4", "Belarus")
    assert result.status == "valid"
    assert result.normalized_plate == "5379MX4"
