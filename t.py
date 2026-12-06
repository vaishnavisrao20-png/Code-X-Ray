def check_even_numbers(limit):
    for number in range(1, limit + 1):
        if number % 2 == 0:
            print(f"{number} is even")
        else:
            print(f"{number} is odd")

check_even_numbers(5)
