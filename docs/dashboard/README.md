# Rebuild the OrderStream dashboard

1. Start the Compose services and open Metabase on port 3000.
2. During first setup, connect PostgreSQL database `analytics` at host
   `warehouse-db`, port `5432`, using `warehouse_reader` and the password
   from the local `.env` file. Use the `mart` schema.
3. Create six SQL questions from `cards.sql`. Run and save each query
   separately in the `Our analytics` collection. The comments give each
   question's name and visualization type.
4. Create a dashboard named `OrderStream | Payments & Fulfillment` in
   `Our analytics`, then add the six saved questions.
5. For `Order tracker`, set `order_id` as an optional Text variable.
   Add a dashboard Text filter with the `Is` operator and label `Order ID`.
   Connect it only to the `order_id` variable in `Order tracker`.
6. Test `Order ID = F01-A`: one row should show 500 EGP, two payment
   attempts, 500 EGP paid, and status `shipped`.
7. Refresh the dashboard after new source transactions. Amounts are
   stored in minor currency units and displayed as EGP after division
   by 100. Payment days in the daily card are UTC.
