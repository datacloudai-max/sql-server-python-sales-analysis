"""Sales analysis: SQL Server -> Python (pyodbc + pandas) in VS Code.

Free tools only. Install once:
    pip install pyodbc sqlalchemy pandas matplotlib
and install an ODBC driver for SQL Server (17 or 18) from Microsoft.
Needs the AdventureWorks2022 sample database on your SQL Server.
"""
from urllib.parse import quote_plus

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
from sqlalchemy import create_engine

# ---------------------------------------------------------------- 1. Connect
SERVER = "YOUR-SERVER-NAME"        # exactly what SSMS shows as "Server name"
DATABASE = "AdventureWorks2022"

CONN_STR = (
    "DRIVER={ODBC Driver 17 for SQL Server};"   # or 18, if that is what you have
    f"SERVER={SERVER};"
    f"DATABASE={DATABASE};"
    "Trusted_Connection=yes;"       # Windows sign-in, so no password in code
    "TrustServerCertificate=yes;"   # OK for a local dev server only
)


def get_engine():
    return create_engine("mssql+pyodbc:///?odbc_connect=" + quote_plus(CONN_STR))


# ----------------------------------------------------------------- 2. Queries
# All three look at orders placed in calendar year 2013.
SQL_REGION = """
SELECT t.Name AS Region,
       COUNT(DISTINCT h.SalesOrderID) AS NumOrders,
       SUM(d.LineTotal) AS Revenue
FROM Sales.SalesOrderHeader h
JOIN Sales.SalesOrderDetail d ON d.SalesOrderID = h.SalesOrderID
JOIN Sales.SalesTerritory t   ON t.TerritoryID  = h.TerritoryID
WHERE h.OrderDate >= '20130101' AND h.OrderDate < '20140101'
GROUP BY t.Name
ORDER BY Revenue DESC
"""

SQL_LINES = """
SELECT h.SalesOrderID AS OrderID,
       h.OrderDate,
       t.Name AS Region,
       p.Name AS ProductName,
       d.LineTotal AS Revenue
FROM Sales.SalesOrderHeader h
JOIN Sales.SalesOrderDetail d ON d.SalesOrderID = h.SalesOrderID
JOIN Sales.SalesTerritory t   ON t.TerritoryID  = h.TerritoryID
JOIN Production.Product p     ON p.ProductID    = d.ProductID
WHERE h.OrderDate >= '20130101' AND h.OrderDate < '20140101'
ORDER BY h.SalesOrderID, d.SalesOrderDetailID
"""

SQL_TOP = """
WITH product_revenue AS (
    SELECT p.Name AS ProductName,
           SUM(d.LineTotal) AS Revenue
    FROM Sales.SalesOrderDetail d
    JOIN Sales.SalesOrderHeader h ON h.SalesOrderID = d.SalesOrderID
    JOIN Production.Product p     ON p.ProductID    = d.ProductID
    WHERE h.OrderDate >= '20130101' AND h.OrderDate < '20140101'
    GROUP BY p.Name
),
ranked AS (
    SELECT ProductName,
           Revenue,
           ROW_NUMBER() OVER (ORDER BY Revenue DESC) AS RevenueRank
    FROM product_revenue
)
SELECT RevenueRank, ProductName, Revenue
FROM ranked
WHERE RevenueRank <= 5
ORDER BY RevenueRank
"""


# ---------------------------------------------------------------- 3. Analysis
def analyse(engine):
    region = pd.read_sql(SQL_REGION, engine)
    lines = pd.read_sql(SQL_LINES, engine, parse_dates=["OrderDate"])
    top = pd.read_sql(SQL_TOP, engine)

    # Monthly revenue and month-over-month growth
    lines["Month"] = lines["OrderDate"].dt.to_period("M").dt.to_timestamp()
    monthly = lines.groupby("Month")["Revenue"].sum().to_frame()
    monthly["MoM %"] = monthly["Revenue"].pct_change() * 100

    total = lines["Revenue"].sum()
    q4 = monthly.loc[monthly.index.month >= 10, "Revenue"].sum()
    kpis = {
        "total": total,
        "orders": lines["OrderID"].nunique(),
        "avg_order": total / lines["OrderID"].nunique(),
        "q4_share": q4 / total * 100,
        "top3_share": top["Revenue"].head(3).sum() / total * 100,
        "best_month": monthly["Revenue"].idxmax(),
    }
    return {"region": region, "monthly": monthly, "top": top, "kpis": kpis}


# ------------------------------------------------------------------ 4. Charts
def make_charts(monthly, top):
    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.plot(monthly.index, monthly["Revenue"], marker="o", color="#1f9d8f", linewidth=2.5)
    ax.set_title("Monthly revenue, 2013", fontsize=16, fontweight="bold")
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    ax.yaxis.set_major_formatter(lambda v, _: f"{v / 1e6:,.1f}M")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig("monthly_revenue.png", dpi=120)

    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.barh(top["ProductName"][::-1], top["Revenue"][::-1], color="#3b82f6")
    ax.set_title("Top 5 products by revenue, 2013", fontsize=16, fontweight="bold")
    ax.xaxis.set_major_formatter(lambda v, _: f"{v / 1e6:,.1f}M")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig("top_products.png", dpi=120)


def report(r):
    pd.options.display.float_format = "{:,.2f}".format
    k = r["kpis"]
    print(r["region"].to_string(index=False))
    print()
    print(r["monthly"].round(1).to_string())
    print()
    print(r["top"].to_string(index=False))
    print()
    print(f"Total revenue : {k['total']:,.0f}")
    print(f"Orders        : {k['orders']:,}")
    print(f"Avg order     : {k['avg_order']:,.2f}")
    print(f"Q4 share      : {k['q4_share']:.1f}%")
    print(f"Top 3 share   : {k['top3_share']:.1f}%")
    print(f"Best month    : {k['best_month']:%B %Y}")


def main():
    engine = get_engine()
    try:
        r = analyse(engine)
    finally:
        engine.dispose()
    make_charts(r["monthly"], r["top"])
    report(r)


if __name__ == "__main__":
    main()
