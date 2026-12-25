from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/v1/recommendations", response_model=dict[str, list[str]])
def list_recommendations(request: Request) -> dict[str, list[str]]:
    return {label: list(entry.steps) for label, entry in request.app.state.recommendations.items()}
