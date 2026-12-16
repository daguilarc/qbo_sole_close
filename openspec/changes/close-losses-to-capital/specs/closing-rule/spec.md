## ADDED Requirements

### Requirement: Losses and uncovered draws close to Paid-In Capital
When Retained Earnings is negative, or is zero and there are draws, the close SHALL take
Retained Earnings and Owner's Draw to zero against Paid-In Capital. It SHALL stop with an
error and post nothing when that, or any other close, would take Paid-In Capital below zero.

#### Scenario: Loss and draws
- **WHEN** Retained Earnings is -1000, Owner's Draw -4000 and Paid-In Capital 10000
- **THEN** the entry is Dr Paid-In Capital 5000, Cr Retained Earnings 1000, Cr Owner's Draw 4000

#### Scenario: Exactly covered, and one cent short
- **WHEN** the same loss and draws meet Paid-In Capital of 5000.00, or of 4999.99
- **THEN** the first posts and leaves Paid-In Capital at zero, and the second is an error

#### Scenario: No retained earnings
- **WHEN** Retained Earnings is 0, Owner's Draw -4000 and Paid-In Capital 10000
- **THEN** the entry is Dr Paid-In Capital 4000, Cr Owner's Draw 4000

#### Scenario: Loss without draws
- **WHEN** Retained Earnings is -1000, Owner's Draw 0 and Paid-In Capital 10000
- **THEN** the entry is Dr Paid-In Capital 1000, Cr Retained Earnings 1000

#### Scenario: Loss and a credit balance in Owner's Draw
- **WHEN** Retained Earnings is -1000, Owner's Draw +700 and Paid-In Capital 10000
- **THEN** the entry is Dr Paid-In Capital 300, Cr Retained Earnings 1000, Dr Owner's Draw 700
