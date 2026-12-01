# Key drift 2026-10-01T11:16:26Z

Pin `b933af157480fa690d018a5b47020da009dbb825`. Upstream HEAD `b933af157480fa690d018a5b47020da009dbb825` (2026-09-29 20:18:49 -0700 Add GPT-6.1 Sol support and TY25 results (#141)), 0 commits ahead.

Changed TY25 keys at HEAD: 0 case(s) . Changed TY25 input files: 0.


Pending (open PRs changing TY25 keys or inputs): 1

- #139 Correct the TY25 CA-007 retirement deduction and the CA-007/CA-008 depreciation input (https://github.com/column-tax/tax-calc-bench/pull/139), head `288a4f2`, updated 2026-10-01
  - ty25-ca-007: 20 leaf change(s)
    - `CA-Return/CA-ReturnData/CAForm540/Tax/StateIncomeTax`: 960 -> 932
    - `CA-Return/CA-ReturnData/CAForm540/TaxableIncome/CAAGI`: 66748 -> 66083
    - `CA-Return/CA-ReturnData/CAForm540/TaxableIncome/CADeductions`: 26800 -> 26850
    - `CA-Return/CA-ReturnData/CAForm540/TaxableIncome/CATaxableIncome`: 39948 -> 39233
    - `CA-Return/CA-ReturnData/CAForm540/TaxableIncome/FederalAGI`: 42561 -> 41896
    - `CA-Return/CA-ReturnData/CAForm540/TaxableIncome/SubtotalAfterCASubtractions`: 42561 -> 41896
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/AdjToFederalItemizedDeductions/CADeductions`: 26800 -> 26850
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/AdjToFederalItemizedDeductions/CAItemizedDeductions`: 26800 -> 26850
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/AdjToFederalItemizedDeductions/FederalAmounts/FederalAGI`: 42561 -> 41896
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/AdjToFederalItemizedDeductions/FederalAmounts/MedicalAndDentalAllowance`: 3192 -> 3142
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/AdjToFederalItemizedDeductions/FederalAmounts/Total`: 27868 -> 27918
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/AdjToFederalItemizedDeductions/FederalAmounts/TotalMedicalAndDentalExpenses`: 5108 -> 5158
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/AdjToFederalItemizedDeductions/JobExpenseAndMiscDeductions/FederalAGI`: 42561 -> 41896
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/AdjToFederalItemizedDeductions/JobExpenseAndMiscDeductions/FederalMiscDeductionAllowance`: 851 -> 838
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/AdjToFederalItemizedDeductions/Total`: 26800 -> 26850
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/AdjToFederalItemizedDeductions/TotalAdjustments`: 26800 -> 26850
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/AdjToFederalItemizedDeductions/TotalItemizedDeductions`: 26800 -> 26850
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/IncomeAdjSchedule/AdjustmentsToIncome/FederalAmounts/NetAdjustments`: 3593 -> 4258
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/IncomeAdjSchedule/AdjustmentsToIncome/FederalAmounts/SEPSimpleQualifiedPlans`: 605 -> 1270
    - `CA-Return/CA-ReturnData/CAForm540ScheduleCA/IncomeAdjSchedule/AdjustmentsToIncome/FederalAmounts/Total`: 42561 -> 41896
  - input files changed: 2
