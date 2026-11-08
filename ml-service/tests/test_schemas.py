from app.schemas import TrainRequest


def _request(**extra):
    return TrainRequest(job_id=1, model_id=1, dataset_id=1, algorithm="ridge", **extra)


def test_null_or_missing_hyperparams_become_empty_dict():
    """Backend отправляет hyperparams=null, если параметры не заданы (регресс найден сквозным тестом)."""
    assert _request(hyperparams=None).hyperparams == {}
    assert _request().hyperparams == {}
    assert _request(hyperparams={"alpha": 2.0}).hyperparams == {"alpha": 2.0}
