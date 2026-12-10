"""Generates data/coimbatore_crime_dataset.csv (SAMPLE data for demo).
Replace with real police/NCRB data when you have it. Add areas in AREAS."""
import csv, random
random.seed(42)
# name: (lat, lon, risk 0-2, area types)
AREAS = {
 "Gandhipuram": (11.0183, 76.9725, 1, ["Commercial"]),
 "RS Puram": (11.0074, 76.9501, 0, ["Commercial", "Residential"]),
 "Peelamedu": (11.0270, 77.0110, 0, ["Residential", "Commercial"]),
 "Saibaba Colony": (11.0245, 76.9490, 0, ["Residential"]),
 "Ukkadam": (10.9880, 76.9600, 2, ["Commercial", "Isolated"]),
 "Singanallur": (10.9990, 77.0270, 1, ["Residential", "Commercial"]),
 "Race Course": (10.9980, 76.9690, 0, ["Residential"]),
 "Town Hall": (10.9925, 76.9615, 1, ["Commercial"]),
 "Hopes College": (11.0245, 77.0000, 0, ["Commercial"]),
 "Vadavalli": (11.0270, 76.9050, 0, ["Residential"]),
 "Thudiyalur": (11.0800, 76.9400, 1, ["Residential", "Industrial"]),
 "Saravanampatti": (11.0780, 76.9970, 0, ["Commercial", "Residential"]),
 "Kuniyamuthur": (10.9500, 76.9650, 2, ["Residential", "Isolated"]),
 "Podanur": (10.9750, 76.9900, 1, ["Industrial", "Residential"]),
 "Ganapathy": (11.0470, 76.9830, 0, ["Residential"]),
 "Kovaipudur": (10.9400, 76.9350, 2, ["Isolated", "Residential"]),
 "Sundarapuram": (10.9550, 76.9780, 1, ["Industrial", "Residential"]),
 "Ramanathapuram": (10.9990, 76.9900, 0, ["Residential"]),
 "Tatabad": (11.0230, 76.9600, 0, ["Residential"]),
 "Sitra": (11.0300, 77.0400, 1, ["Industrial"]),
 "Kalapatti": (11.0770, 77.0300, 1, ["Residential", "Industrial"]),
 "Neelambur": (11.0300, 77.0600, 2, ["Isolated", "Industrial"]),
 "Ondipudur": (11.0000, 77.0450, 1, ["Industrial"]),
 "Vellalore": (10.9650, 77.0450, 2, ["Isolated", "Industrial"]),
 "Selvapuram": (10.9850, 76.9400, 1, ["Residential"]),
 "Telungupalayam": (11.0200, 76.9250, 1, ["Residential", "Isolated"]),
 "Kavundampalayam": (11.0600, 76.9400, 1, ["Residential"]),
 "Eachanari": (10.9300, 76.9700, 1, ["Isolated", "Industrial"]),
 "Kurichi": (10.9600, 76.9600, 1, ["Residential"]),
 "Coimbatore Junction": (11.0003, 76.9660, 1, ["Commercial"]),
 "Brookefields": (11.0130, 76.9680, 0, ["Commercial"]),
 "Avarampalayam": (11.0350, 77.0000, 0, ["Residential"]),
}
TIMES = ["Morning", "Afternoon", "Evening", "Night"]
rows = []
for name, (la, lo, risk, types) in AREAS.items():
    for _ in range(80):
        t = random.choice(TIMES); at = random.choice(types)
        light = 1 if random.random() > 0.15 + 0.2 * risk else 0
        cctv = 1 if random.random() > 0.3 + 0.2 * risk else 0
        pol = round(random.uniform(0.2, 1.5) + 0.8 * risk, 2)
        score = 1.3 * risk + (1.6 if t == "Night" else 0.6 if t == "Evening" else 0) \
            + (0 if light else 1) + (0 if cctv else 0.7) + 0.5 * pol \
            + (0.8 if at == "Isolated" else 0) + random.uniform(-0.5, 0.5)
        lvl = "Unsafe" if score >= 4.2 else "Moderate" if score >= 2.8 else "Safe"
        rows.append([round(la + random.uniform(-.005, .005), 6), round(lo + random.uniform(-.005, .005), 6),
                     t, at, light, cctv, pol, lvl])
with open("data/coimbatore_crime_dataset.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["latitude","longitude","time_of_day","area_type","street_lighting","cctv_nearby","police_distance_km","safety_level"])
    w.writerows(rows)
with open("data/areas.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["name","latitude","longitude"])
    for n,(la,lo,_,_) in AREAS.items(): w.writerow([n,la,lo])
print(len(rows), "rows,", len(AREAS), "areas")
