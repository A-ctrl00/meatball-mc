"""Noms de circuits iRacing connus, pour corriger les noms mal lus par l'OCR (« Kancac Snaadwavy » -> « Kansas Speedway »)."""
import difflib, re
CIRCUITS = [
 'Daytona International Speedway', 'Talladega Superspeedway', 'Kansas Speedway', 'EchoPark Speedway (Atlanta)', 'Atlanta Motor Speedway',
 'Homestead Miami Speedway', 'Indianapolis Motor Speedway', 'Charlotte Motor Speedway', 'Road America', 'Richmond Raceway',
 'Michigan International Speedway', 'Auto Club Speedway', 'Bristol Motor Speedway', 'Mobility Resort Motegi', 'North Wilkesboro Speedway',
 'Circuit des 24 Heures du Mans', 'Phoenix Raceway', 'Chicagoland Speedway', 'Watkins Glen International', 'Circuit de Spa-Francorchamps',
 'Kentucky Speedway', 'The Milwaukee Mile', 'New Hampshire Motor Speedway', 'Las Vegas Motor Speedway', "Kevin Harvick's Kern Raceway",
 'Pocono Raceway', 'Iowa Speedway', 'Texas Motor Speedway', 'Nurburgring Nordschleife', 'Nurburgring Grand-Prix-Strecke', 'Circuit Paul Ricard',
 'Rockingham Speedway', 'Sonoma Raceway', 'Dover Motor Speedway', 'Hockenheimring Baden-Württemberg', 'Martinsville Speedway',
 'Summit Point Raceway', 'Darlington Raceway', 'USA International Speedway', 'Autodromo Nazionale Monza', 'Concord Speedway',
 'Suzuka International Racing Course', 'Nashville Superspeedway', 'Gateway Motorsports Park', 'World Wide Technology Raceway',
 'Circuit of the Americas', 'Lime Rock Park', 'Long Beach Street Circuit', 'Detroit Belle Isle', 'WeatherTech Raceway at Laguna Seca',
 'Road Atlanta', 'Mid-Ohio Sports Car Course', 'Virginia International Raceway', 'Silverstone Circuit', 'Circuit Zandvoort',
 'Red Bull Ring', 'Circuit de Barcelona Catalunya', 'Autodromo Enzo e Dino Ferrari', 'Fuji International Speedway', 'Okayama International Circuit',
 'Oulton Park Circuit', 'Brands Hatch Circuit', 'Donington Park Racing Circuit', 'Mount Panorama Circuit', 'Interlagos', 'Canadian Tire Motorsport Park',
 'Circuit Gilles Villeneuve', 'Sebring International Raceway', 'Lucas Oil Indianapolis Raceway Park', 'Bowman Gray Stadium', 'Southern National Motorsports Park',
 'Lanier National Speedway', 'Langley Speedway', 'Eldora Speedway', 'Knoxville Raceway', 'The Bullring', 'Irwindale Speedway', 'Five Flags Speedway',
 'Oxford Plains Speedway', 'Stafford Motor Speedway', 'Thompson International Speedway', 'South Boston Speedway', 'Myrtle Beach Speedway',
 'Hickory Motor Speedway', 'Limaland Motorsports Park', 'Kokomo Speedway', 'Williams Grove Speedway', 'Volusia Speedway Park', 'Cedar Lake Speedway',
 'Charlotte Motor Speedway Roval', 'Daytona Road Course', 'Qualcomm Circuit (Naval Base Coronado)', 'Chili Bowl', 'Snetterton Circuit', 'Knockhill Racing Circuit',
 'Algarve International Circuit', 'Misano World Circuit', 'Circuit de Navarra', 'Tsukuba Circuit', 'Winton Motor Raceway', 'Sandown International Motor Raceway',
 'Phillip Island Circuit', 'Wild West Motorsports Park', 'Thompson Speedway Motorsports Park', 'Circuit de Ledenon', 'Rudskogen Motorsenter',
 'Motorsport Arena Oschersleben', 'iRacing Superspeedway', 'Nurburgring Combined', 'Autodromo Jose Carlos Pace', 'Daytona Rallycross and Dirt Road', 'Circuito de Navarra', 'Miami International Autodrome', 'Jeddah Corniche Circuit', 'Hungaroring', 'Imola', 'Zolder', 'Circuit de Nevers Magny-Cours',
]
def normaliser(nom):
    if not nom: return nom
    n = re.sub(r'^Fixed by [^-]+-\s*', '', nom.strip())
    n = re.sub(r'\s+(?:FIXED|OPEN)$', '', n)
    leg = re.match(r'\[Legacy\]\s*(.+?)\s*-\s*\d{4}', n)
    base = leg.group(1) if leg else n
    if base in CIRCUITS: return n
    bas = {c.lower(): c for c in CIRCUITS}
    m = difflib.get_close_matches(base.lower(), list(bas), n=1, cutoff=0.55)
    if m: return ('[Legacy] ' + bas[m[0]] + ' - ' + leg.group(0)[-4:]) if leg else bas[m[0]]
    # préfixe : « Michigan International Speedway eS »
    for c in sorted(CIRCUITS, key=len, reverse=True):
        if base.lower().startswith(c.lower()): return c
    return n if len(re.sub(r'[^A-Za-z]', '', n)) >= 6 else None
