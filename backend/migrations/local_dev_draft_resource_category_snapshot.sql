/*
  DEPRECATED — use the two-script workflow (SSMS 22, PriceTrack_Dev):

  1) local_dev_resource_category_schema.sql
  2) local_dev_resource_category_verification.sql

  This single-file script mixed DDL and data inspection in one batch, which can
  trigger SQL Server Msg 207 compile-time errors before the column exists.
  Do not run this file.
*/