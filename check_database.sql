-- Run this in SSMS first: it confirms AdventureWorks2022 is on your server.
SELECT COUNT(*)       AS Orders,
       MIN(OrderDate) AS FirstOrder,
       MAX(OrderDate) AS LastOrder,
       (SELECT COUNT(*) FROM AdventureWorks2022.Sales.SalesOrderDetail) AS OrderLines,
       (SELECT COUNT(*) FROM AdventureWorks2022.Sales.SalesTerritory)   AS Territories,
       (SELECT COUNT(*) FROM AdventureWorks2022.Production.Product)     AS Products
FROM AdventureWorks2022.Sales.SalesOrderHeader;
