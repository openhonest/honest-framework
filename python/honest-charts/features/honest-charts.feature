Feature: honest-charts declarative SVG chart rendering

  Scenario: validate_series_points handles missing None figures and rejects NaN
    Given points with finite values and one None missing figure
    When validate_series_points is called
    Then valid is True and missing_count is 1 while NaN returns Fault invalid_point_value

  Scenario: select_period_series enforces closed period modes
    Given a dataset with annual and quarterly_ttm series
    When select_period_series is called
    Then valid modes return points and unknown modes return Fault period_mode_invalid

  Scenario: render_svg_chart draws distinct bar and line geometry and escapes XSS
    Given 3 points and a title containing script tags
    When render_svg_chart is called for bar and line
    Then well-formed SVG is returned with rect for bar, polyline for line, and escaped markup

  Scenario: build_period_chart selects period series and renders SVG
    Given a valid period chart request
    When build_period_chart is called
    Then a well-formed SVG chart payload is returned
