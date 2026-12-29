Feature: Communication between a Mars rover and Earth
  As a mission controller
  I want to receive data from the rover through the orbiter
  so that I can carry out research and react quickly to failures.

  @KA1
  Scenario: TA-01 Complete data in a typical day
    Given a mission with the "nominal" preset
    When the mission ends
    Then Earth has 100% of the data of every class
    And no bundle was lost

  @KA2
  Scenario Outline: TA-02 Alarms arrive on time
    Given a mission with the "<preset>" preset
    When the mission is repeated 5 times
    Then 95% of alarms arrive within 150 minutes
    And the median alarm delivery time is shorter than for science data

    Examples:
      | preset   |
      | nominal  |
      | noise    |
      | far-mars |

  @KA3
  Scenario: TA-03 Every bundle reaches the receiver exactly once
    Given a mission with the "noise" preset
    When the mission ends
    Then the network discarded at least 1 duplicate
    And the receiver got no bundle twice

  @KA4
  Scenario Outline: TA-04 Interference does not cause data loss
    Given a mission with the "nominal" preset
    And a loss of <loss>% of frames on every link
    When the mission ends
    Then Earth has 100% of the data of every class

    Examples:
      | loss |
      | 0    |
      | 10   |
      | 25   |

  @KA5
  Scenario: TA-05 Recovery after a solar flare
    Given a mission with the "solar-flare" preset
    When the mission ends
    Then Earth received no bundle during the flare
    And the backlog arrived within 4 hours after the end of the flare
    And Earth has 100% of the data of every class

  @KA6
  Scenario: TA-06 When memory runs out only science data is lost
    Given a mission with the "small-memory" preset
    When the mission ends
    Then Earth has 100% of the data of class "alarms"
    And Earth has 100% of the data of class "telemetry"
    And part of the data of class "science" was lost
    And the fate of every bundle is known

  @KA7
  Scenario: TA-07 The link is well utilised despite the delay
    Given a mission with the "nominal" preset
    When the mission ends
    Then it delivers at least 10 times more bytes than the "stop-and-wait" preset

  @KA8
  Scenario Outline: TA-08 Transmission only in contact windows
    Given a mission with the "<preset>" preset
    When the mission ends
    Then every rover and orbiter transmission fits in a contact window

    Examples:
      | preset      |
      | nominal     |
      | solar-flare |

  @KA9
  Scenario: TA-09 The result is reproducible
    Given a mission with the "noise" preset
    When the mission ends
    Then a repetition with the same seed gives an identical result
    And a repetition with a different run number gives a different result
