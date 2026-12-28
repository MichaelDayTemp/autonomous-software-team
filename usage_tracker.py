
# Standard API pricing per million tokens.
# Pricing reference: December 27, 2026.
# Estimates exclude cache discounts and extra fees.

MODEL_PRICING = {
    "gpt-6-luna": {
        "input": 0.10,
        "output": 0.50
    },
    "gpt-6.1-terra": {
        "input": 1.00,
        "output": 5.00
    },
    "gpt-6.2-sol": {
        "input": 2.00,
        "output": 10.00
    },
    "gpt-6.3-astra": {
        "input": 8.00,
        "output": 40.00
    }
}


def calculate_cost(
    model: str,
    input_tokens: int,
    output_tokens: int
) -> float:

    if model not in MODEL_PRICING:
        raise ValueError(f"Unsupported model: {model}")

    if input_tokens < 0 or output_tokens < 0:
        raise ValueError("Token counts cannot be negative.")

    pricing = MODEL_PRICING[model]

    input_price = pricing["input"]
    output_price = pricing["output"]

    if input_tokens > 272_000:
        input_price *= 2
        output_price *= 1.5

    input_cost = input_tokens * input_price / 1_000_000
    output_cost = output_tokens * output_price / 1_000_000

    return input_cost + output_cost


class UsageTracker:

    def __init__(self):
        self.total_input_tokens = 0
        self.total_output_tokens = 0
        self.total_cost = 0.0
        self.request_count = 0
        self.agent_usage = {}


    def record(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
        agent_name: str
    ) -> float:
    
        cost = calculate_cost(
            model,
            input_tokens,
            output_tokens
        )
    
        self.total_input_tokens += input_tokens
        self.total_output_tokens += output_tokens
        self.total_cost += cost
        self.request_count += 1
    
        if agent_name not in self.agent_usage:
            self.agent_usage[agent_name] = {
                "requests": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "estimated_cost_usd": 0.0
            }
    
        agent = self.agent_usage[agent_name]
    
        agent["requests"] += 1
        agent["input_tokens"] += input_tokens
        agent["output_tokens"] += output_tokens
        agent["estimated_cost_usd"] += cost
    
        return cost
    

    def summary(self) -> dict:
        return {
            "requests": self.request_count,
            "input_tokens": self.total_input_tokens,
            "output_tokens": self.total_output_tokens,
            "total_tokens": (
                self.total_input_tokens
                + self.total_output_tokens
            ),
            "estimated_cost_usd": self.total_cost,
            "agents": self.agent_usage
        }

