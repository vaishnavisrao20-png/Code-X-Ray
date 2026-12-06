import os
import json

balance = 1000


def login(pin):
    if pin == 1234:
        return True
    return False


def withdraw(amount, account_type, is_active, has_overdraft):
    if is_active:
        if account_type == "savings":
            if amount > balance:
                if has_overdraft and amount < balance + 500:
                    return "overdraft used"
                else:
                    return "insufficient"
            else:
                return "ok"
        elif account_type == "current":
            for i in range(3):
                if amount > 100 and amount < 5000:
                    print("retry", i)
    return "inactive"


def deposit(amount):
    """Add money to the account."""
    # TODO: add maximum deposit limit
    return balance + amount


def old_report():
    print("this function is never used")


def main():
    if login(1234):
        print(withdraw(200, "savings", True, False))
        print(deposit(500))


main()