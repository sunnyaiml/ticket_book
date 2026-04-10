from core.playbook import BookingPlaybook, PassengerFieldSet


def test_playbook_ex1_ready_when_book_now_payload_present():
    playbook = BookingPlaybook(
        book_now_selector="button:has-text('Book Now')",
        book_now_x=200.0,
        book_now_y=320.0,
        book_now_confirmed=True,
    )
    assert playbook.is_ready_for_ex1() is True


def test_playbook_mark_built_sets_timestamp():
    playbook = BookingPlaybook(passenger_fields=[PassengerFieldSet(0, "p-autocomplete")])
    assert playbook.playbook_built_at == 0.0
    playbook.mark_built()
    assert playbook.playbook_built_at > 0.0
