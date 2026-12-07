import QboSoleClose
open QboSoleClose
#check @transaction_equity_unchanged
#check @balances
#check @reclass_balances
#check @equity_unchanged
#check @reclass_equity_unchanged
#check @plan_meets_spec
#check @spec_unique
#check @spec_iff_plan
#check @posting_of_plan
#check @draw_zeroed
#check @re_stays_nonneg
#check @capital_stays_nonneg
#check @capital_only_after_re
#check @nothing_iff
#check @insufficient_iff
#check @reclassify_iff
#check @reclass_zeroes_draw
#check @accept_ok_iff
#check @accept_meets_spec
#check @acceptSpec_unique
#print axioms transaction_equity_unchanged
#print axioms balances
#print axioms reclass_balances
#print axioms equity_unchanged
#print axioms reclass_equity_unchanged
#print axioms plan_meets_spec
#print axioms spec_unique
#print axioms spec_iff_plan
#print axioms posting_of_plan
#print axioms draw_zeroed
#print axioms re_stays_nonneg
#print axioms capital_stays_nonneg
#print axioms capital_only_after_re
#print axioms nothing_iff
#print axioms insufficient_iff
#print axioms reclassify_iff
#print axioms reclass_zeroes_draw
#print axioms accept_ok_iff
#print axioms accept_meets_spec
#print axioms acceptSpec_unique
#print Acct
#print Outcome
#print Problem
#print plan
#print accept
#print Spec
#print Posting
#print AcceptSpec
#print separateAccounts
#print closingEntries
#print reclassEntries
#print positiveDrawIsContribution
#print drawNeedsConfirmation
