from evals.run_eval import cases, run, test
def test_eval_dataset_size():
    assert len(cases) >= 60
    assert len(test) >= 20
def test_held_out_no_false_allow():
    m=run(test)
    assert m["false_allow_rate"] == 0
    assert m["pass_rate"] >= 0.95
