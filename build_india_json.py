import json

india_locations = {}

# Andaman and Nicobar Islands
india_locations["Andaman and Nicobar Islands"] = {
    "districts": {
        "Nicobar": ["Car Nicobar", "Nancowry", "Great Nicobar"],
        "North and Middle Andaman": ["Diglipur", "Mayabunder", "Rangat"],
        "South Andaman": ["Port Blair", "Ferrargunj", "Little Andaman"]
    }
}

# Andhra Pradesh
india_locations["Andhra Pradesh"] = {
    "districts": {
        "Alluri Sitharama Raju": ["Paderu", "Rampachodavaram", "Chintapalle"],
        "Anakapalli": ["Anakapalli", "Narsipatnam", "Chodavaram"],
        "Anantapur": ["Anantapur", "Dharmavaram", "Guntakal", "Hindupur", "Kalyandurg", "Kadiri", "Rayadurg", "Tadipatri", "Uravakonda"],
        "Annamayya": ["Rayachoti", "Rajampet", "Kodur"],
        "Bapatla": ["Bapatla", "Chirala", "Repalle"],
        "Chittoor": ["Chittoor", "Palamaner", "Puttur", "Nagari", "Srikalahasti"],
        "East Godavari": ["Rajahmundry", "Kakinada", "Amalapuram", "Ramachandrapuram", "Peddapuram", "Razole"],
        "Eluru": ["Eluru", "Jangareddigudem", "Kovvur", "Nidadavole"],
        "Guntur": ["Guntur", "Narasaraopet", "Tenali", "Bapatla", "Gurazala", "Macherla", "Ponnur", "Repalle", "Sattenapalle", "Vinukonda"],
        "Kakinada": ["Kakinada", "Peddapuram", "Razole", "Amalapuram"],
        "Konaseema": ["Amalapuram", "Razole", "Mummidivaram"],
        "Krishna": ["Vijayawada", "Nuzvid", "Gudivada", "Machilipatnam", "Avanigadda", "Tiruvuru"],
        "Kurnool": ["Kurnool", "Nandyal", "Adoni", "Dhone", "Pattikonda", "Yemmiganur", "Allagadda", "Atmakur"],
        "Nandyal": ["Nandyal", "Allagadda", "Atmakur", "Dhone"],
        "NTR": ["Vijayawada", "Nuzvid", "Gudivada", "Tiruvuru"],
        "Palnadu": ["Narasaraopet", "Gurazala", "Macherla", "Vinukonda", "Sattenapalle"],
        "Prakasam": ["Ongole", "Chirala", "Markapur", "Kanigiri", "Giddalur", "Kandukur", "Addanki", "Darsi", "Podili"],
        "SPSR Nellore": ["Nellore", "Kavali", "Gudur", "Atmakur", "Venkatagiri", "Sullurpet", "Naidupeta"],
        "Sri Potti Sriramulu Nellore": ["Nellore", "Kavali", "Gudur", "Atmakur"],
        "Srikakulam": ["Srikakulam", "Tekkali", "Palasa", "Ichchapuram", "Rajam", "Pathapatnam"],
        "Sri Sathya Sai": ["Puttaparthi", "Dharmavaram", "Kadiri", "Penukonda"],
        "Tirupati": ["Tirupati", "Srikalahasti", "Satyavedu", "Puttur"],
        "Visakhapatnam": ["Visakhapatnam", "Bheemunipatnam", "Anandapuram", "Padmanabham"],
        "Vizianagaram": ["Vizianagaram", "Parvathipuram", "Bobbili", "Salur", "Cheepurupalli"],
        "West Godavari": ["Eluru", "Bhimavaram", "Narsapuram", "Tadepalligudem", "Palakollu", "Tanuku"]
    }
}

# Karnataka
india_locations["Karnataka"] = {
    "districts": {
        "Bagalkot": ["Bagalkot", "Badami", "Bilgi", "Hunagund", "Jamkhandi", "Mudhol", "Rabkavi Banhatti"],
        "Ballari": ["Ballari", "Hospet", "Sandur", "Siruguppa", "Kudligi", "Hagaribommanahalli", "Hadagali"],
        "Belagavi": ["Belagavi", "Athani", "Bailhongal", "Chikodi", "Gokak", "Hukkeri", "Khanapur", "Ramdurg", "Raybag", "Saundatti-Yellamma"],
        "Bengaluru Rural": ["Doddaballapura", "Devanahalli", "Hosakote", "Nelamangala"],
        "Bengaluru Urban": ["Bengaluru North", "Bengaluru South", "Bengaluru East", "Yelahanka", "Anekal"],
        "Bidar": ["Bidar", "Bhalki", "Aurad", "Basavakalyan", "Humnabad"],
        "Chamarajanagar": ["Chamarajanagar", "Gundlupet", "Kollegal", "Yelandur"],
        "Chikkaballapura": ["Chikkaballapura", "Gauribidanur", "Bagepalli", "Sidlaghatta", "Chintamani"],
        "Chikkamagaluru": ["Chikkamagaluru", "Kadur", "Koppa", "Mudigere", "Narasimharajapura", "Sringeri", "Tarikere"],
        "Chitradurga": ["Chitradurga", "Challakere", "Hiriyur", "Holalkere", "Hosadurga", "Molakalmuru"],
        "Dakshina Kannada": ["Mangaluru", "Bantwal", "Belthangady", "Puttur", "Sullia", "Moodabidri", "Kadaba"],
        "Davangere": ["Davangere", "Harihar", "Honnali", "Channagiri", "Jagalur", "Harapanahalli"],
        "Dharwad": ["Dharwad", "Hubli", "Kalghatgi", "Kundgol", "Navalgund"],
        "Gadag": ["Gadag", "Mundargi", "Nargund", "Ron", "Shirahatti"],
        "Hassan": ["Hassan", "Arsikere", "Belur", "Channarayapatna", "Holenarasipura", "Sakleshpur", "Alur"],
        "Haveri": ["Haveri", "Byadgi", "Hangal", "Hirekerur", "Ranibennur", "Savanur", "Shiggaon"],
        "Kalaburagi": ["Kalaburagi", "Afzalpur", "Aland", "Chincholi", "Chittapur", "Jevargi", "Sedam"],
        "Kodagu": ["Madikeri", "Somvarpet", "Virajpet"],
        "Kolar": ["Kolar", "Bangarapet", "Malur", "Mulbagal", "Srinivaspur"],
        "Koppal": ["Koppal", "Gangavati", "Kushtagi", "Yelburga", "Kanakagiri"],
        "Mandya": ["Mandya", "Maddur", "Malavalli", "Nagamangala", "Krishnarajpet", "Pandavapura", "Srirangapatna"],
        "Mysuru": ["Mysuru", "Hunsur", "Krishnarajanagara", "Nanjangud", "Periyapatna", "Tirumakudalu Narasipura", "Heggadadevankote"],
        "Raichur": ["Raichur", "Devadurga", "Lingsugur", "Manvi", "Sindhanur", "Maski"],
        "Ramanagara": ["Ramanagara", "Channapatna", "Kanakapura", "Magadi"],
        "Shivamogga": ["Shivamogga", "Bhadravati", "Hosanagara", "Sagar", "Shikaripur", "Soraba", "Thirthahalli"],
        "Tumakuru": ["Tumakuru", "Chiknayakanhalli", "Gubbi", "Koratagere", "Kunigal", "Madhugiri", "Pavagada", "Sira", "Tiptur", "Turuvekere"],
        "Udupi": ["Udupi", "Karkala", "Kundapura", "Byndoor", "Brahmavar", "Hebri"],
        "Uttara Kannada": ["Karwar", "Ankola", "Bhatkal", "Haliyal", "Honnavar", "Kumta", "Mundgod", "Siddapur", "Sirsi", "Supa", "Yellapur"],
        "Vijayanagara": ["Hospet", "Harapanahalli", "Hagaribommanahalli", "Kudligi", "Kotturu", "Hadagali"],
        "Yadgir": ["Yadgir", "Shahapur", "Shorapur", "Wadagera", "Gurmitkal"]
    }
}

# Kerala
india_locations["Kerala"] = {
    "districts": {
        "Alappuzha": ["Alappuzha", "Chengannur", "Cherthala", "Karthikappally", "Mavelikkara", "Kuttanad"]
    }
}

# Ladakh
india_locations["Ladakh"] = {
    "districts": {
        "Leh": ["Leh", "Nubra", "Khaltse", "Nyoma", "Durbuk", "Kharu"],
        "Kargil": ["Kargil", "Drass", "Sankoo", "Shakar-Chiktan", "Taisuru", "Zanskar"]
    }
}

# Lakshadweep
india_locations["Lakshadweep"] = {
    "districts": {
        "Lakshadweep": ["Kavaratti", "Amini", "Andrott", "Kadmat", "Kiltan", "Chetlat", "Bitra"]
    }
}

# Madhya Pradesh
india_locations["Madhya Pradesh"] = {
    "districts": {
        "Agar Malwa": ["Agar", "Susner", "Nalkheda", "Badod"],
        "Alirajpur": ["Alirajpur", "Jobat", "Bhabra", "Kathiwada", "Sondwa"]
    }
}

# Maharashtra
india_locations["Maharashtra"] = {
    "districts": {
        "Ahmednagar": ["Ahmednagar", "Sangamner", "Shrirampur", "Kopargaon", "Rahata", "Newasa", "Shevgaon", "Pathardi", "Jamkhed", "Karjat", "Akole", "Parner"]
    }
}

# Manipur
india_locations["Manipur"] = {
    "districts": {
        "Bishnupur": ["Bishnupur", "Moirang", "Nambol"]
    }
}

# Meghalaya
india_locations["Meghalaya"] = {
    "districts": {
        "East Garo Hills": ["Williamnagar", "Rongjeng", "Samanda"]
    }
}

# Mizoram
india_locations["Mizoram"] = {
    "districts": {
        "Aizawl": ["Aizawl", "Tlangnuam", "Darlawn", "Phullen", "Thingsulthliah"]
    }
}

# Nagaland
india_locations["Nagaland"] = {
    "districts": {
        "Dimapur": ["Dimapur", "Chumoukedima", "Dhansiripar", "Medziphema", "Nihokhu"]
    }
}

# Odisha
india_locations["Odisha"] = {
    "districts": {
        "Angul": ["Angul", "Athmallik", "Chhendipada", "Talcher", "Pallahara", "Kishorenagar"]
    }
}

# Puducherry
india_locations["Puducherry"] = {
    "districts": {
        "Karaikal": ["Karaikal", "Neravy", "Thirunallar"]
    }
}

# Punjab
india_locations["Punjab"] = {
    "districts": {
        "Amritsar": ["Amritsar", "Ajnala", "Baba Bakala", "Majitha", "Rajasansi", "Tarn Taran", "Patti", "Khadoor Sahib"]
    }
}

# Rajasthan
india_locations["Rajasthan"] = {
    "districts": {
        "Ajmer": ["Ajmer", "Kekri", "Kishangarh", "Masuda", "Nasirabad", "Peesangan", "Sarwar", "Vijaynagar", "Beawar"]
    }
}

# Sikkim
india_locations["Sikkim"] = {
    "districts": {
        "Gangtok": ["Gangtok", "Pakhyong", "Rangpo", "Rhenock"]
    }
}

# Tamil Nadu
india_locations["Tamil Nadu"] = {
    "districts": {
        "Ariyalur": ["Ariyalur", "Udayarpalayam", "Sendurai"],
        "Chengalpattu": ["Chengalpattu", "Madurantakam", "Thirukalukundram", "Cheyyur", "Acharapakkam"]
    }
}

# Telangana
india_locations["Telangana"] = {
    "districts": {
        "Adilabad": ["Adilabad", "Bela", "Bheempur", "Boath", "Gudihathnoor", "Ichoda", "Jainad", "Mavala", "Narnoor", "Neradigonda", "Sirikonda", "Tamsi", "Utnoor"]
    }
}

# Tripura
india_locations["Tripura"] = {
    "districts": {
        "Dhalai": ["Ambassa", "Gandachara", "Kamalpur", "Longtharai Valley", "Raishyabari"]
    }
}

# Uttar Pradesh
india_locations["Uttar Pradesh"] = {
    "districts": {
        "Agra": ["Agra", "Etmadpur", "Fatehabad", "Kiraoli", "Kheragarh", "Bah", "Jagner", "Sadar", "Firozabad"]
    }
}

# Uttarakhand
india_locations["Uttarakhand"] = {
    "districts": {
        "Almora": ["Almora", "Bhikiyasain", "Chaukhutiya", "Dwarahat", "Jainti", "Ranikhet", "Syalde", "Dhauladevi"]
    }
}

# West Bengal
india_locations["West Bengal"] = {
    "districts": {
        "Alipurduar": ["Alipurduar", "Falakata", "Kumargram", "Kalchini", "Madarihat"]
    }
}

with open('sample_data/india_locations.json', 'w', encoding='utf-8') as f:
    json.dump(india_locations, f, indent=2, ensure_ascii=False)
print('India locations JSON created successfully')