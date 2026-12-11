
from datetime import datetime, timedelta

sponsors = [
    {
        "venue": "Velvet Bar",
        "campaign": "Weekend Special",
        "offer": "20% off selected food items",
        "valid_until": "2026-12-31"
    },
    {
        "venue": "Caspian Kitchen",
        "campaign": "Dinner for Friends",
        "offer": "Complimentary dessert for groups of 6 or more",
        "valid_until": "2026-12-25"
    },
    {
        "venue": "Midnight Lounge",
        "campaign": "VIP Experience",
        "offer": "15% off VIP table bookings",
        "valid_until": "2026-12-30"
    }
]

events = [
    {
        "name": "Midnight House Party",
        "venue": "Midnight Lounge",
        "date": "2026-12-12",
        "time": "23:00",
        "music": "Deep House",
        "entry_fee": 30,
        "dress_code": "Smart Casual",
        "entry_requirement": "18+"
    },
    {
        "name": "Bring Your Own Bottle Night",
        "venue": "Velvet Bar",
        "date": "2026-12-19",
        "time": "21:00",
        "music": "Jazz and House",
        "entry_fee": 0,
        "dress_code": "Casual",
        "entry_requirement": "18+ and bring a bottle"
    },
    {
        "name": "Christmas Dinner",
        "venue": "Caspian Kitchen",
        "date": "2026-12-25",
        "time": "19:00",
        "music": "Live Jazz",
        "entry_fee": 80,
        "dress_code": "Elegant",
        "entry_requirement": "Reservation required"
    }
]

venues = [
    {
        "name": "Midnight Lounge",
        "category": "Club",
        "location": "Port Baku",
        "capacity": 200,
        "current_guests": 150,
        "female": 90,
        "male": 60,
        "table_price": 300,
        "tables": [
            {"id": 1, "status": "Occupied"},
            {"id": 2, "status": "Available"},
            {"id": 3, "status": "Occupied"},
            {
                "id": 4,
                "status": "Reserved",
                "expires_at": datetime.now() + timedelta(minutes=31)
            },
            {"id": 5, "status": "Available"},
            {"id": 6, "status": "Occupied"},
            {"id": 7, "status": "Available"},
            {"id": 8, "status": "Occupied"}
        ]
    },
    {
        "name": "Caspian Kitchen",
        "category": "Restaurant",
        "location": "White City",
        "capacity": 100,
        "current_guests": 40,
        "female": 20,
        "male": 20,
        "table_price": 100
    },
    {
        "name": "Velvet Bar",
        "category": "Bar",
        "location": "Fountain Square",
        "capacity": 80,
        "current_guests": 60,
        "female": 25,
        "male": 35,
        "table_price": 150
    }
]


# Welcome message

print("Welcome to Baku Social!")
print("Discover restaurants, bars, clubs and events.")
print("All venue statistics and campaigns are simulated.\n")

search = input(
    "Enter venue name or type events: "
).strip().lower()


# Upcoming events

if search in ["events", "/events", "parties"]:

    print("\n--- UPCOMING EVENTS ---")
    print("Demo events")

    for event in events:
        print("\nEvent:", event["name"])
        print("Venue:", event["venue"])
        print("Date:", event["date"])
        print("Time:", event["time"])
        print("Music:", event["music"])
        print("Entry fee:", event["entry_fee"], "AZN")
        print("Dress code:", event["dress_code"])
        print("Requirements:", event["entry_requirement"])
        print("--------------------")

    quit()


# Venue search

found = False

for venue in venues:
    if search and search in venue["name"].lower():

        capacity = venue["capacity"]
        guests = venue["current_guests"]

        occupancy = guests / capacity * 100
        available = capacity - guests

        female_ratio = venue["female"] / guests * 100 if guests > 0 else 0
        male_ratio = venue["male"] / guests * 100 if guests > 0 else 0

        if occupancy >= 90:
            status = "Almost full"
        elif occupancy >= 70:
            status = "Busy"
        elif occupancy >= 40:
            status = "Moderate"
        else:
            status = "Quiet"

        print("\n--- VENUE INFORMATION ---")
        print("Name:", venue["name"])
        print("Category:", venue["category"])
        print("Location:", venue["location"])
        print("Occupancy:", round(occupancy, 1), "%")
        print("Remaining capacity:", available)
        print("Female:", round(female_ratio, 1), "%")
        print("Male:", round(male_ratio, 1), "%")
        print("Status:", status)
        print("Table price:", venue["table_price"], "AZN")
        print("Statistics: Simulated data")


        # Seating availability

        if "tables" in venue:

            print("\n--- SEATING AVAILABILITY ---")

            grid = []

            for table in venue["tables"]:

                if table["status"] == "Occupied":
                    colour = "🔴"

                elif table["status"] == "Available":
                    colour = "🟢"

                else:
                    colour = "🟡"

                if table["status"] == "Reserved" and "expires_at" in table:

                    remaining = table["expires_at"] - datetime.now()

                    if remaining.total_seconds() <= 0:

                        table["status"] = "Available"
                        colour = "🟢"

                        print(colour, "Table", table["id"], "Available")

                    else:

                        minutes = int(
                            (remaining.total_seconds() + 59) // 60
                        )

                        print(
                            colour,
                            "Table",
                            table["id"],
                            f"Reserved - potentially free in {minutes} min"
                        )

                else:

                    print(colour, "Table", table["id"], table["status"])
                grid.append(colour + str(table["id"]))


            # Floor plan

            print("\n--- FLOOR PLAN ---")
            print("      DJ BOOTH")
            print()
            print(grid[0], "           ", grid[1])
            print(grid[2], "   DANCE   ", grid[3])
            print(grid[4], "   FLOOR   ", grid[5])
            print(grid[6], "           ", grid[7])
            print()
            print("BAR        ENTRANCE")
            print()
            print("🔴 Occupied")
            print("🟢 Available")
            print("🟡 Reserved")


        # Booking calculator

        print("\n--- BOOKING CALCULATOR ---")

        table_price = venue["table_price"]
        booking_fee = table_price * 0.03
        total_price = table_price + booking_fee

        while True:

            guest_input = input("How many guests? ").strip()

            if guest_input.isdecimal() and int(guest_input) > 0:
                people = int(guest_input)
                break

            print("Please enter a valid number of guests.")

        per_person = total_price / people

        print(f"Table price: {table_price:.2f} AZN")
        print(f"Booking fee (3%): {booking_fee:.2f} AZN")
        print(f"Total price: {total_price:.2f} AZN")
        print(f"Per person: {per_person:.2f} AZN")


        # Table reservation

        if "tables" in venue:

            choice = input(
                "\nWhich table would you like to book? (or cancel): "
            ).strip().lower()

            while True:

                if choice in ["cancel", "no", "n"]:
                    print("Booking cancelled.")
                    break

                if not choice.isdecimal():

                    print("Please enter a valid table number.")

                    choice = input(
                        "Choose a table or type cancel: "
                    ).strip().lower()

                    continue

                table_id = int(choice)
                table_found = False
                booking_successful = False

                for table in venue["tables"]:

                    if table["id"] == table_id:

                        table_found = True

                        if table["status"] == "Available":

                            print("\n--- BOOKING SUMMARY ---")
                            print("Venue:", venue["name"])
                            print("Table:", table_id)
                            print("Guests:", people)
                            print(f"Table price: {table_price:.2f} AZN")
                            print(f"Booking fee (3%): {booking_fee:.2f} AZN")
                            print(f"Total: {total_price:.2f} AZN")
                            print(f"Per person: {per_person:.2f} AZN")


                            # Reservation confirmation

                            while True:

                                confirm = input(
                                    "\nAre you sure you want to book? (yes/no): "
                                ).strip().lower()

                                if confirm in ["yes", "y", "no", "n"]:
                                    break

                                print("Please enter yes or no.")


                            if confirm in ["yes", "y"]:

                                table["status"] = "Reserved"
                                table["expires_at"] = datetime.now() + timedelta(hours=2)

                                print("\n--- TEMPORARY RESERVATION ---")
                                print("Venue:", venue["name"])
                                print("Table:", table_id)
                                print("Guests:", people)
                                print(f"Total: {total_price:.2f} AZN")
                                print("Status: Pending payment")
                                print("🟡 Reservation hold: 2 hours")
                                print(
                                    "Payment deadline:",
                                    table["expires_at"].strftime("%d/%m/%Y %H:%M:%S")
                                )
                                print("Payment is required to confirm your booking.")


                                # Payment instructions

                                print("\n--- LOCK IN YOUR PLACE ---")
                                print("Contact our administrator now")
                                print("to receive your secure payment link.")

                                print("\nMessage to administrator:")

                                print(
                                    f"Hello, I would like to confirm my "
                                    f"reservation at {venue['name']}, "
                                    f"Table {table_id}, for {people} guests. "
                                    f"Please send me the payment link "
                                    f"for {total_price:.2f} AZN."
                                )

                                print("\nPayment link: Pending administrator response")
                                print("Demo reservation - No actual payment required.")

                                booking_successful = True

                            else:

                                print("Reservation not confirmed.")
                                print("The table remains available.")


                        elif table["status"] == "Occupied":

                            print("Sorry, this table is occupied.")

                        else:

                            print("Sorry, this table is already reserved.")

                        break


                if not table_found:
                    print("Table does not exist.")

                if booking_successful:
                    break


                # Alternative table suggestions

                print("\n--- AVAILABLE TABLES ---")

                available_tables = 0

                for table in venue["tables"]:

                    if table["status"] == "Available":

                        print("🟢 Table", table["id"])
                        available_tables += 1

                if available_tables == 0:

                    print("No available tables remaining.")
                    break


                # Improved retry system

                while True:

                    retry = input(
                        "\nWould you like to pick another table? "
                        "(yes/no or enter table number): "
                    ).strip().lower()

                    if retry in ["yes", "y"]:

                        choice = input(
                            "Which table would you like to book? "
                        ).strip().lower()

                        break

                    elif retry in ["no", "n", "cancel"]:

                        choice = "cancel"
                        break

                    elif retry.isdecimal():

                        choice = retry
                        break

                    else:

                        print("Enter yes, no or a valid table number.")

        else:

            print("\nTable reservations are not yet available for this venue.")

        found = True
        break


# Venue not found

if not found:

    print("Venue not found.")


# Sponsored campaigns

if found:

    for sponsor in sponsors:

        if sponsor["venue"] != venue["name"]:

            print("\n--- SPONSORED MESSAGE ---")
            print("Demo ad - Fictional campaign")
            print(sponsor["venue"])
            print(sponsor["campaign"])
            print(sponsor["offer"])
            print("Valid until:", sponsor["valid_until"])

            break

