from app.workers.tasks import ping


def test_ping_task_runs() -> None:
    # .apply() runs the task in-process, so this needs no running worker.
    assert ping.apply().get() == "pong"
