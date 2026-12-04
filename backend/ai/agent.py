
"""
WattWise AI - Gemini Energy Advisor

Gemini explains verified Python calculations.
If the API is unavailable, a deterministic fallback is used.
"""

import os
import json

from dotenv import load_dotenv
from google import genai
from google.genai import types

from backend.ai.tools import build_verified_results_tool

load_dotenv()


def create_fallback_response(question: str, results: dict) -> dict:
    """Provide a useful response without calling Gemini."""

    saved = results.get("energy_saved_kwh", 0)
    savings = results.get("monthly_cost_savings", 0)
    percentage = results.get("savings_percentage", 0)
    payback = results.get("payback_months")

    message = (
        f"Your proposed optimization saves approximately "
        f"{saved} kWh per month, reducing the estimated "
        f"electricity cost by ₹{savings} per month. "
        f"The estimated energy reduction is {percentage}%."
    )

    if payback is not None:
        message += (
            f" Based on the supplied investment cost, "
            f"the simple payback period is {payback} months."
        )
    else:
        message += (
            " A payback period cannot be calculated because "
            "there is no positive monthly saving with an investment."
        )

    message += (
        " These are estimates based on the supplied appliance "
        "and tariff assumptions."
    )

    return {
        "answer": message,
        "source": "rule_based_fallback",
        "calculation_results": results,
    }


def ask_energy_advisor(
    question: str,
    calculation_results: dict,
) -> dict:

    if not question or not question.strip():
        raise ValueError("Please enter a question.")

    if not isinstance(calculation_results, dict):
        raise ValueError("Calculation results must be a dictionary.")

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return create_fallback_response(
            question, calculation_results
        )

    try:
        client = genai.Client(api_key=api_key)

        verified_tool = build_verified_results_tool(
            calculation_results
        )

        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

        prompt = f"""
You are WattWise AI, an energy advisor for small businesses.

User question:
{question}

Instructions:
1. Use the get_verified_energy_results tool to retrieve the
   supplied Python calculation results.
2. Explain the results in simple language.
3. Never invent or modify numerical values.
4. Do not claim estimated values are measured values.
5. Mention important assumptions and limitations.
6. Give practical suggestions without compromising essential
   business operations.
7. If the data is insufficient, clearly say so.
"""

        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                tools=[verified_tool],
                temperature=0.2,
            ),
        )

        answer = response.text

        if not answer:
            raise RuntimeError("Gemini returned an empty response.")

        return {
            "answer": answer,
            "source": "gemini",
            "calculation_results": calculation_results,
        }

    except Exception as exc:
        print(
            f"[Gemini Advisor Error] "
            f"{type(exc).__name__}: {exc}"
        )
        return create_fallback_response(
            question, calculation_results
        )
def create_recommendation_fallback(
    question: str,
    results: dict,
) -> dict:
    """Explain ranked recommendations without Gemini."""

    affordable = results.get("recommendations", [])
    outside_budget = results.get("outside_budget_options", [])

    if affordable:
        best = affordable[0]

        answer = (
            f"Based on your monthly budget of "
            f"₹{results['monthly_budget']}, "
            f"your first priority should be: "
            f"{best['title']}. "
            f"It is expected to save approximately "
            f"{best['monthly_energy_saved_kwh']} kWh "
            f"and ₹{best['monthly_cost_savings']} per month. "
            f"The upfront investment is "
            f"₹{best['investment_cost']}."
        )
    else:
        answer = (
            "No proposed actions currently fit your monthly "
            "budget. Consider reviewing the budget or "
            "evaluating lower-cost actions."
        )

    if outside_budget:
        answer += (
            f" There are also {len(outside_budget)} "
            f"options outside your current budget."
        )

    answer += (
        " These figures are estimates based on the supplied "
        "appliance details, operating hours and electricity tariff."
    )

    return {
        "answer": answer,
        "source": "rule_based_fallback",
        "recommendation_results": results,
    }
def ask_recommendation_advisor(
    question: str,
    recommendation_results: dict,
) -> dict:
    """Use Gemini to explain verified ranked recommendations."""

    if not question or not question.strip():
        raise ValueError("Please enter a question.")

    if not isinstance(recommendation_results, dict):
        raise ValueError("Recommendation results must be a dictionary.")

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        return create_recommendation_fallback(
            question, recommendation_results
        )

    try:
        client = genai.Client(api_key=api_key)

        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

        verified_data = json.dumps(
            recommendation_results,
            ensure_ascii=False,
        )

        prompt = f"""
You are WattWise AI, an energy advisor for small businesses.

USER QUESTION:
{question}

VERIFIED PYTHON RECOMMENDATION RESULTS:
{verified_data}

Instructions:
1. Explain which affordable recommendations should be
   prioritized and why.
2. Compare investment cost, monthly savings and payback.
3. Explain outside-budget options separately.
4. Never invent, modify or estimate new numerical values.
5. Use only numerical values present in the supplied results.
6. Do not describe estimated savings as guaranteed savings.
7. Do not recommend compromising essential business operations.
8. Give practical, simple advice to a small business owner.
9. If no recommendations fit the budget, explain this clearly.
10. Mention that results depend on the supplied assumptions.

Do not claim that you independently measured energy consumption.
"""

        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
            ),
        )

        answer = response.text

        if not answer:
            raise RuntimeError("Gemini returned an empty response.")

        return {
            "answer": answer,
            "source": "gemini",
            "recommendation_results": recommendation_results,
        }

    except Exception as exc:
        print(
            f"[Gemini Recommendation Error] "
            f"{type(exc).__name__}: {exc}"
        )

        return create_recommendation_fallback(
            question, recommendation_results
        )