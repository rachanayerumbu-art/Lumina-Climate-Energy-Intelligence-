
"""
WattWise AI - Verified Calculation Tools

These tools expose already-calculated Python results to Gemini.
Gemini does not independently calculate electricity savings.
"""


def build_verified_results_tool(calculation_results: dict):
    """
    Create a tool that returns verified results from the optimizer.
    """

    def get_verified_energy_results() -> dict:
        """Retrieve verified energy consumption, savings and payback results."""
        return calculation_results

    return get_verified_energy_results
