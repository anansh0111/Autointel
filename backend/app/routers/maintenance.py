from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.security import get_current_user

router = APIRouter(prefix="/api/maintenance", tags=["Predictive Maintenance"])


@router.get("/risk-scores")
def risk_scores(top_n: int = Query(50, le=500), db: Session = Depends(get_db), user=Depends(get_current_user)):
    from app.ml.predict_maintenance import score_fleet
    return score_fleet(db, top_n=top_n)


@router.get("/feature-importance")
def feature_importance(user=Depends(get_current_user)):
    """SHAP-based global feature importance — the Explainable AI requirement from the spec."""
    from app.ml.predict_maintenance import get_feature_importance
    return get_feature_importance()
