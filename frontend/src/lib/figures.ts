/** Plain names for the figures and ratios that the backend saves under short codes. */

const NAMES: Record<string, string> = {
  as_of_date: "Cut-off date",
  revenue: "Revenue", cost_of_sales: "Cost of sales", operating_profit: "Operating profit", ebit: "Earnings before interest and tax", depreciation_amortisation: "Depreciation and amortisation", adjusted_ebitda: "Adjusted EBITDA",
  ebitda_adjustments_published: "EBITDA adjustments are published", operating_lease_cost_in_ebitda: "Lease cost inside EBITDA", interest_expense: "Interest expense", interest_capitalised: "Interest added to assets", net_profit: "Net profit",
  net_profit_attributable: "Net profit for shareholders", pre_tax_profit: "Profit before tax", income_tax_expense: "Tax expense", cash_tax: "Tax paid in cash", impairment_losses: "Impairment losses", impairment_of_intangibles: "Impairment of intangibles", one_off_gains: "One-off gains", one_off_gains_after_tax: "One-off gains after tax",
  one_off_losses: "One-off losses", operating_cash_flow: "Operating cash flow", capital_spending: "Capital spending", maintenance_capex: "Upkeep spending", capex_next_12m: "Capital spending planned for 12 months", working_capital_change: "Change in working capital",
  dividends_and_distributions: "Dividends and distributions", cash_unrestricted: "Cash", cash_restricted: "Restricted cash", short_term_debt: "Short-term debt", long_term_debt: "Long-term debt", total_debt_reported: "Total debt, as reported",
  finance_leases_current: "Finance leases due in 12 months", finance_leases_noncurrent: "Finance leases due later", convertible_bonds_current: "Convertible bonds due in 12 months", convertible_bonds_noncurrent: "Convertible bonds due later",
  lease_liabilities_due_12m: "Leases due in 12 months", lease_liabilities_noncurrent: "Leases due later", receivables: "Money owed by customers", payables: "Money owed to suppliers", largest_customer_revenue: "Revenue from the largest customer", largest_customer_share: "Largest customer's share of revenue",
  fx_rate_average: "Average exchange rate", fx_rate_closing: "Closing exchange rate", principal_due_12m: "Principal due in 12 months", debt_due_by_year: "Debt due in one year", debt_repayable_on_demand: "Loans the bank can call back at any time", on_demand_due_after_12m: "Of these, due after 12 months",
  undrawn_committed_lines: "Undrawn bank lines, committed", undrawn_lines_unconfirmed: "Undrawn bank lines, not confirmed", unhedged_foreign_debt: "Foreign debt without a hedge", guarantees_given: "Guarantees for outside parties", funds_raised_after_year_end: "Money raised after the year end",
  new_loan_amount: "Loan requested", new_loan_rate: "Interest rate of the loan", new_loan_years: "Loan period in years", group_yearly_sales: "Yearly sales of the group", staff_count: "Number of staff", collateral_value: "Value of the security",
  bank_receipts_6m: "Business receipts in 6 months", bank_payments_6m: "Business payments in 6 months", bank_statement_tax_paid: "Tax paid in 6 months", covenant_min_debt_service_cover: "Loan condition: lowest debt service cover", covenant_max_gross_leverage: "Loan condition: highest gross leverage",
  covenant_max_net_leverage: "Loan condition: highest net leverage", covenant_min_interest_cover: "Loan condition: lowest interest cover", covenant_max_debt_to_equity: "Loan condition: highest debt to equity", covenant_compliance_stated: "The company met its loan conditions", covenant_waiver: "Waiver of a loan condition",
  shares_diluted: "Share count, diluted", minority_interests: "Minority interests", associates: "Stakes in other companies", wacc: "Average cost of capital", peer_pe: "P/E of a similar company", peer_ev_ebitda: "EV/EBITDA of a similar company", peer_price_to_book: "Price-to-book of a similar company",
  peer_net_profit_growth: "Profit growth of a similar company", cet1_ratio: "CET1 capital ratio", cet1_requirement: "CET1 requirement", cet1_requirement_next: "CET1 requirement later", cet1_minimum: "CET1 legal minimum", cet1_capital: "CET1 capital", cet1_capital_raised_after: "CET1 capital raised since",
  lcr: "Liquidity coverage ratio", nsfr: "Net stable funding ratio", bad_loans: "Impaired loans", total_loans: "Total loans", cost_to_income: "Cost-to-income ratio", latest_quarter_profit: "Profit of the latest quarter", latest_quarter_one_off_gains: "One-off gains in the latest quarter",
  deposits: "Customer deposits", deposits_prior_quarter: "Customer deposits a quarter earlier", deposits_change_quarter: "Change in deposits in the quarter", large_withdrawal_confirmed: "Large withdrawal confirmed", unrealised_bond_losses: "Losses on bonds not yet booked", bonds_at_cost_book_value: "Bonds held at cost, book value",
  bonds_at_cost_fair_value: "Bonds held at cost, market value", uninsured_deposits_share: "Uninsured share of deposits", solvency_capital_base: "Capital base", solvency_prescribed_capital: "Capital the regulator requires", cash_balance: "Cash held", client_money: "Clients' money inside the cash",
  customer_prepayments: "Money customers paid in advance", monthly_net_burn: "Net cash used each month", net_burn_period: "Net cash used in the period", new_recurring_revenue_period: "New yearly recurring revenue", sales_marketing_spend: "Sales and marketing spending", monthly_revenue_per_customer: "Monthly revenue per customer",
  monthly_churn: "Customers lost each month", fixed_commitments: "Payments that can't be cancelled", one_off_revenue: "Revenue from an event that won't last", platform_sales_value: "Value of sales on the platform", requests_total: "All requests", requests_matched: "Requests that found a match", purchases_total: "All purchases",
  purchases_repeat: "Purchases by returning users", pre_money_valuation: "Valuation before the round", new_investment: "New money in this round", option_pool_new: "New option pool",
};

const CAPITALS: Record<string, string> = { ebitda: "EBITDA", cet1: "CET1", lcr: "LCR", nsfr: "NSFR", roe: "ROE", ipo: "IPO", sfc: "SFC", hkma: "HKMA", hkex: "HKEX", hk: "HK", us: "US", sec: "SEC", ceo: "CEO", cfo: "CFO", lei: "LEI", esg: "ESG", rmb: "RMB", hkd: "HKD", usd: "USD", ai: "AI", covid: "COVID", eps: "EPS", gaap: "GAAP", ifrs: "IFRS" };

const upperFirst = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** "cash_unrestricted" is "Cash". A name that isn't known is read as words. */
export const itemName = (item: string) => NAMES[item] ?? upperFirst(item.split("_").map((word) => CAPITALS[word] ?? word).join(" "));

/** What is missing, for a reader. A gap holds a figure's code, or words with codes in them. */
export function gapName(item: string): string {
  if (/^[a-z0-9_]+$/.test(item)) return itemName(item);
  return upperFirst(readCodes(item).trim());
}

/** "the as_of_date is" is "the cut-off date is". */
export function readCodes(text: string): string {
  return text.replace(/\b[a-z0-9]+(?:_[a-z0-9]+)+\b/g, (code) => {
    const name = itemName(code);
    return /^[A-Z][a-z]/.test(name) ? name.charAt(0).toLowerCase() + name.slice(1) : name;
  });
}

/** What each ratio shows. It explains the test, never the company's result. */
export const MEANINGS: Record<string, string> = {
  L1: "Shows if a year's earnings, after tax and upkeep, can pay the interest and the debt due that year.", L2: "Shows how many times operating profit covers the interest bill.", L3: "Shows how many years of earnings it would take to repay all debt after using the cash.",
  L4: "Shows how many years of earnings it would take to repay all debt.", L5: "Shows if cash and bank lines can repay the debt that is due within 12 months.", L6: "Shows if assets that turn into cash within a year cover the bills of that year.", L7: "The same as the current ratio, but without the stock that still has to be sold.",
  L8: "Compares debt, after cash, with the owners' money in the company.", L9: "Shows how much of what the company has is paid for with borrowed money.", L10: "Compares the loan with the value of the asset behind it.", L11: "Shows how much of the revenue would go if the largest customer left.",
  L12: "Shows if it takes longer than a year ago to turn sales into cash.", L13: "Shows how many times earnings before interest, tax and depreciation cover the interest bill.", L14: "Shows how much debt is in a currency that the company doesn't earn.", L15: "Shows how much the company could owe for others outside its group.",
  L16: "Shows if earnings, after tax and upkeep, can pay the interest.", L17: "Shows if the cash that comes in over 12 months covers the cash that goes out.", L18: "Shows if the business itself brings in cash before it pays interest.",
  E1: "Shows how much of the profit arrived as cash.", E2: "Shows if unpaid customer bills grow faster than sales.", E3: "Shows how much of the profit came from gains that won't repeat.", E4: "Shows how many times profit covers the dividend.", E5: "Shows how many times free cash flow covers the dividend.",
  E6: "Shows how fast the number of shares grows, which makes each share a smaller part of the company.", E7: "Shows how much of the owners' money is goodwill from buying other companies.", E8: "Shows how many of the controlling holder's shares are pledged for loans.", E9: "Shows if the company earns more on its capital than that capital costs.",
  S1: "Shows how many months the cash lasts at today's spending.", S2: "Shows how much cash is used to win 1.00 of new yearly revenue.", S3: "Compares what a customer brings in with the cost of winning that customer.", S4: "Shows how many months it takes to earn back the cost of winning a customer.",
  S5: "Shows how much of the revenue would go if the largest customer left.", S6: "Compares payments that can't be cancelled with the cash that is free to use.", S7: "Shows how much revenue comes from an event that won't last.", S8: "Shows if the company is losing paying customers.",
  M1: "Shows how much of each sale the platform keeps.", M2: "Shows how many requests find a match.", M3: "Shows how many purchases come from returning users.", M4: "Shows if each sale earns or loses money.",
  K1: "Shows the bank's strongest capital, read against its own legal requirement.", K2: "Shows if the bank could pay out in a 30-day crisis.", K3: "Shows if the bank's long-term lending has long-term funding.", K4: "Shows how many of the bank's loans aren't being paid back as agreed.", K5: "Shows how much of the bank's income its costs use up.",
  K6: "Shows if the bank earns more than its owners expect for the risk.", K7: "Shows if deposits and profit are holding up.", K8: "Compares losses on bonds that aren't booked yet with the bank's capital.", K9: "Shows how much of the deposits has no deposit protection, and could leave quickly.",
  N1: "Compares the insurer's capital with what its regulator requires.", N2: "Shows if claims and costs are lower than the premiums earned.", N3: "Shows if the insurer earns more than its owners expect for the risk.",
  T1: "Shows if the loan's period is within what we allow for this kind of borrower.", T2: "Shows if the loan is repaid before the asset wears out.", T3: "Shows if cash covers interest and repayments in every year of the loan.", T4: "Shows if the borrower has named the cash for a large final payment.",
};
