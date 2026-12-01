"""Three agents (finance, sales, marketing) on shared read-only tools and one semantic layer."""


def get_agent(name: str, **kw):
    from .finance_agent import FinanceAgent
    from .marketing_agent import MarketingAgent
    from .sales_agent import SalesAgent
    return {"finance": FinanceAgent, "sales": SalesAgent, "marketing": MarketingAgent}[name](**kw)
