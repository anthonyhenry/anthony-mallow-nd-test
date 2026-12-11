import re
from copy import deepcopy


def build_expression_context(
    game_state,
    places,
    player_name
):
    """Build the variables available to Archie expressions."""

    context = deepcopy(game_state)

    context["places"] = deepcopy(places)
    context["player_name"] = player_name

    return context

def resolve_expressions(text, context):
    """Resolve Archie-style ${...} Python expressions."""

    if not isinstance(text, str):
        return text

    allowed_builtins = {
        "len": len,
        "str": str,
        "int": int,
        "bool": bool,
        "list": list,
        "dict": dict,
        "any": any,
        "all": all,
        "min": min,
        "max": max,
        "sum": sum,
        "range": range,
        "sorted": sorted
    }

    evaluation_scope = {
        **context,
        "__builtins__": allowed_builtins
    }

    def replace_expression(match):

        expression = match.group(1)

        try:
            result = eval(
                expression,
                evaluation_scope
            )

            return str(result)

        except Exception as error:
            raise ValueError(
                f"Could not resolve expression: "
                f"{expression}\n{error}"
            ) from error

    return re.sub(
        r"\$\{(.*?)\}",
        replace_expression,
        text,
        flags=re.DOTALL
    )