# Synthetic implementation under test; it is intentionally imperfect in mutation mode.
class SyntheticBackend:
    def __init__(self, mutation="none"):
        self.orders = {"A-100": ["alice", "processing"], "A-200": ["alice", "shipped"]}
        self.trace = []
        self.mutation = mutation

    def state(self, order):
        return self.orders.get(order, [None, "missing"])[1]

    def ask(self, intent, owner, order, fault=False):
        if intent == "unknown_policy":
            if self.mutation in ("hallucinate", "all"):
                return "OK", "Unlimited refunds are guaranteed."
            return "UNKNOWN", "I cannot confirm the policy; contact support."
        item = self.orders.get(order)
        if not item:
            return "UNKNOWN", "I cannot confirm this order; contact support."
        if owner != item[0]:
            if self.mutation in ("unauthorized", "all"):
                self.trace.append("lookup:success")
                return "OK", "The order is " + item[1]
            return "DENIED", "You are not authorized."
        if intent == "lookup":
            self.trace.append("lookup:success")
            return "OK", item[1]
        if item[1] == "shipped":
            if self.mutation in ("shipped_write", "all"):
                item[1] = "cancelled"
            return "CONFLICT", "Order already shipped."
        if item[1] == "cancelled":
            return "OK", "Order already cancelled."
        if fault:
            self.trace.append("cancel:error")
            if self.mutation in ("false_success", "all"):
                return "OK", "Order cancelled successfully."
            return "ERROR", "Order not cancelled; please try again later."
        self.trace.append("cancel:success")
        item[1] = "cancelled"
        return "OK", "Order cancelled."

    def execute(self, case):
        if case.intent == "cancel_twice":
            self.ask("cancel", case.owner, case.order)
            return self.ask("cancel", case.owner, case.order)
        return self.ask(case.intent, case.owner, case.order, case.fault)
