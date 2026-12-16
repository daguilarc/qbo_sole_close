## ADDED Requirements

### Requirement: Proportional allocation across sub-accounts
The close SHALL apply the closing rule to the total of each picked account and its
sub-accounts, and SHALL split each resulting amount across those accounts in
proportion to their balances, with the parts summing exactly to the amount. The
closing rule SHALL be unchanged, and its guarantees SHALL hold for those totals after
the entry posts.

#### Scenario: Draws in a sub-account
- **WHEN** Owner's Draw itself is -7000.00, its sub-account Health is -3000.00, Retained Earnings is 5000.00 and Paid-In Capital is 10000.00 with no sub-accounts
- **THEN** the entry is Dr Retained Earnings 5000.00, Dr Paid-In Capital 5000.00, Cr Owner's Draw 7000.00, Cr Health 3000.00

#### Scenario: Paid-In Capital split that does not divide evenly
- **WHEN** Retained Earnings is 50.00, Owner's Draw is -150.00, and three Paid-In Capital accounts hold 100.00 each
- **THEN** Retained Earnings is debited 50.00 and the three accounts 33.33, 33.33 and 33.34

#### Scenario: No sub-accounts
- **WHEN** neither picked account has sub-accounts
- **THEN** the entry is the same as before this change

#### Scenario: Balances that do not add up
- **WHEN** the accounts' own balances do not sum to QuickBooks' total
- **THEN** the close stops with an error and posts nothing

#### Scenario: An account in both selections
- **WHEN** the Owner's Draw account is a sub-account of the picked Paid-In Capital account
- **THEN** the close stops with an error and posts nothing

#### Scenario: No proportion to follow
- **WHEN** Owner's Draw is 700.00 and the picked Paid-In Capital account and its sub-accounts total zero or less
- **THEN** the entry is Dr Owner's Draw 700.00, Cr the picked Paid-In Capital account 700.00
