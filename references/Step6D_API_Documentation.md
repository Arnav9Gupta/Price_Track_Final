# Step 6D resource APIs

Base route: `/pricing-cases/{case_id}/draft/resources`. POST creates (201), GET lists, GET `/{resource_id}` retrieves, PATCH `/{resource_id}` updates, DELETE `/{resource_id}` deletes (204). List accepts `delivery_side=Onshore|Offshore`. Authentication dependency is unchanged and rejects live requests until a real provider exists; only tests override it.

Example POST: `{"delivery_side":"Onshore","role_ref":"Example role","people":1.25,"months":6,"billability_pct":0.8,"unused_capacity_covered":false,"effective_cost_rate":45,"effective_price_rate":90,"rate_currency":"USD"}`. PATCH uses the same editable field names, excluding omitted fields. Required fields cannot be patched to null; nullable rates can be cleared explicitly. Unknown fields, IDs in bodies and original rate/source fields return 422. Booleans must be JSON true/false (UI Yes/No must map explicitly).

Response includes draft_resource_id, draft_id, input fields, original rate/source fields (null on new manually entered estimates), and derived unused_capacity_pct as 0..100. Stored billability is 0..1. Decimal values serialize as strings. Positive People and Months permit fractional estimates with SQL decimal(9,2) precision; rates are nonnegative decimal(19,6). Cost and price edits are independent. No financial totals are calculated.

404: draft/resource absent or resource belongs to another draft. 403: principal is not case creator. 409: noneditable draft or dependent-record conflict. 422: input validation. 503: write database failure. The creator-only rule is a conservative interim restriction, not an approved broad role mapping; assigned-user and BU permission policy remains blocked for later confirmation. No demo role is granted permanent production access.
