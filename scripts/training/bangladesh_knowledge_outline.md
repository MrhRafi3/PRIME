# PRIME Bangladesh Knowledge Outline (Offline Preparation)

**Version:** 1.0.0  
**Status:** Offline preparation only — no external API generation  
**Language:** English-only (PRIME LanguageMode = EN)  
**Schema:** v1.1.0 with optional provenance metadata  

This document provides stable, source-backed knowledge facts across all 15 Bangladesh knowledge domains (A–O). All facts are limited to stable knowledge suitable for LoRA fine-tuning. Dynamic facts (current prices, salaries, schedules, officeholders, laws, weather, exchange rates) are explicitly excluded or flagged for retrieval.

---

## Domain A — Geography and Places

### Stable Facts
- Bangladesh has 8 administrative divisions: Barishal, Chattogram, Dhaka, Khulna, Mymensingh, Rajshahi, Rangpur, Sylhet.
- Dhaka is the capital city of Bangladesh.
- Bangladesh is located in South Asia, bordered by India on the west, north, and east, and by Myanmar on the southeast.
- The Bay of Bengal lies to the south of Bangladesh.
- Major rivers include the Padma, Jamuna (Yamuna), Meghna, and Brahmaputra.
- The Sundarbans is the world's largest mangrove forest, located in the coastal region of Bangladesh.
- Bangladesh has a tropical monsoon climate with high humidity and significant seasonal rainfall.

### Dynamic Facts to Avoid
- Current district and upazila counts (administrative boundaries may change).
- Specific road networks, bridge names, or railway routes.
- Current tourist destination status or entry fees.
- Exact population figures per division (census data changes).

### Categories: instruction_following, multi_step_reasoning, context_management

---

## Domain B — History and Liberation

### Stable Facts
- The Language Movement of 1952 was a pivotal political movement in which students and activists protested for recognition of Bangla as a state language of Pakistan.
- February 21 is observed as Language Martyrs' Day (now International Mother Language Day).
- Bangladesh declared independence on March 26, 1971.
- The Bangladesh Liberation War took place in 1971, culminating in victory on December 16, 1971 (Victory Day).
- Bangabandhu Sheikh Mujibur Rahman is recognized as the founding leader of Bangladesh.
- The Constitution of Bangladesh was adopted in 1972.

### Dynamic Facts to Avoid
- Specific casualty figures from the Liberation War (historical estimates vary).
- Current political officeholders or party positions.
- Recent historical interpretations or debates.

### Categories: instruction_following, prime_personality

---

## Domain C — People and Lifestyle

### Stable Facts
- Bangladeshi society places strong emphasis on family relationships and extended family networks.
- Hospitality is a valued cultural practice; guests are typically offered food and drink.
- Traditional clothing for women includes the shari (sari); for men, panjabi and lungi are common traditional garments.
- Rural and urban lifestyles differ significantly in housing, occupation, and daily routines.
- Eating with the right hand is a common traditional practice in many households.
- Respect for elders is an important social value in Bangladeshi culture.

### Dynamic Facts to Avoid
- Current marriage age statistics or trends.
- Modern youth fashion or entertainment preferences.
- Specific urban housing costs or rental prices.

### Categories: personal_assistant, prime_personality

---

## Domain D — Language and Communication

### Stable Facts
- Bangla (Bengali) is the official state language of Bangladesh.
- English is widely used in education, business, government, and legal contexts.
- Banglish (Bangla written in Latin script, often mixed with English) is common in informal digital communication.
- Formal and informal address forms exist in Bangla, reflecting social hierarchy and respect.
- Common greetings in Bangla include "Nomoshkar" (formal greeting).
- English-medium and Bangla-medium education streams both exist in Bangladesh.

### Dynamic Facts to Avoid
- Current number of English-medium schools.
- Specific slang terms that evolve rapidly.
- Regional dialect variations that require linguistic fieldwork.

### Categories: instruction_following, prime_personality

---

## Domain E — Culture and Traditions

### Stable Facts
- Pohela Boishakh (Bengali New Year) is celebrated on April 14 and is a major cultural festival.
- Ekushey February (February 21) commemorates the Language Movement and is observed as International Mother Language Day.
- Independence Day is March 26; Victory Day is December 16.
- Traditional Bangladeshi music includes Baul, Bhatiyali, and Nazrul Sangeet traditions.
- Traditional clothing for festivals includes shari for women and panjabi for men.
- Bangladeshi weddings often include multi-day ceremonies with pre-wedding rituals such as Gaye Holud.
- Religious diversity in Bangladesh includes Muslim, Hindu, Buddhist, and Christian communities.

### Dynamic Facts to Avoid
- Current festival dates beyond fixed calendar dates (some religious festivals follow lunar calendars).
- Specific attendance figures for cultural events.
- Contemporary fashion trends for traditional clothing.

### Categories: instruction_following, prime_personality

---

## Domain F — Education

### Stable Facts
- Bangladesh's education system includes primary, secondary, higher secondary, and tertiary levels.
- The Secondary School Certificate (SSC) examination is taken at the end of grade 10.
- The Higher Secondary Certificate (HSC) examination is taken at the end of grade 12.
- Education boards administer public examinations across different regions of Bangladesh.
- Public and private universities both operate in Bangladesh.
- Polytechnic institutes offer diploma-level technical education.
- Scholarships and stipends are available for students at various levels.

### Dynamic Facts to Avoid
- Current SSC/HSC pass rates or grading thresholds.
- Current university admission deadlines or seat counts.
- Specific scholarship amounts or application dates.

### Categories: instruction_following, multi_step_reasoning, personal_assistant

---

## Domain G — Economy, Jobs and Business

### Stable Facts
- The ready-made garments (RMG) industry is a major export sector for Bangladesh.
- Agriculture remains a significant sector, employing a large portion of the population.
- Major agricultural products include rice, jute, tea, and various vegetables.
- Fisheries and livestock contribute to the national economy.
- Remittances from Bangladeshi workers abroad are an important source of foreign exchange.
- Small businesses and microenterprises are widespread in both urban and rural areas.
- Freelancing and remote work have grown as income sources for Bangladeshi professionals.
- Mobile financial services (MFS) are widely used for payments and money transfers.

### Dynamic Facts to Avoid
- Current GDP figures, growth rates, or inflation rates.
- Specific salary ranges for any profession.
- Current export/import values or trade balances.
- Stock market indices or currency exchange rates.

### Categories: instruction_following, multi_step_reasoning

---

## Domain H — Technology and Digital Bangladesh

### Stable Facts
- Mobile phone penetration is widespread across urban and rural Bangladesh.
- Mobile financial services (MFS) such as bKash and Nagad enable digital payments and money transfers.
- Internet connectivity is available through mobile networks and broadband in many areas.
- The government has pursued digital service initiatives under the "Digital Bangladesh" vision.
- E-commerce platforms operate for online shopping and service booking.
- Common online scams include phishing, SIM swap fraud, and fake job offers.
- Basic cybersecurity practices include not sharing OTPs, PINs, or personal information with unknown callers.

### Dynamic Facts to Avoid
- Current internet subscriber counts or broadband speeds.
- Specific mobile financial service transaction limits or fees.
- Current e-commerce platform market share or delivery coverage.
- Latest cybersecurity threat alerts.

### Categories: instruction_following, error_recovery, tool_selection

---

## Domain I — Transportation and Travel

### Stable Facts
- Common transportation modes in Bangladesh include bus, train, launch (river ferry), CNG auto-rickshaw, cycle rickshaw, and ride-sharing services.
- Intercity train services connect major cities including Dhaka, Chattogram, Khulna, Rajshahi, and Sylhet.
- Dhaka Metro Rail (MRT Line 6) operates in the capital city.
- River transport (launches and ferries) is important for travel in riverine regions.
- Road traffic congestion is a common challenge in major cities, particularly Dhaka.
- Road safety is a recognized concern; helmet use is required for motorcyclists.

### Dynamic Facts to Avoid
- Current train schedules, departure times, or platform numbers.
- Current bus or launch fares.
- Current ride-sharing surge pricing or availability.
- Flight schedules or airport procedures.

### Categories: instruction_following, personal_assistant

---

## Domain J — Food and Nutrition Culture

### Stable Facts
- Rice is the staple food of Bangladesh, typically eaten with fish, vegetables, lentils, and sometimes meat.
- Hilsa (Ilish) is widely regarded as the national fish of Bangladesh.
- Common meals include breakfast, lunch, and dinner, with rice central to lunch and dinner.
- Popular traditional dishes include pitha (rice cakes), biryani, khichuri, and various fish curries.
- Street food culture includes items like fuchka, chotpoti, and jhalmuri in urban areas.
- Common spices and ingredients include mustard oil, turmeric, cumin, coriander, ginger, garlic, and green chilies.
- Tea is a commonly consumed beverage.

### Dynamic Facts to Avoid
- Current food prices or market rates.
- Specific restaurant names or ratings.
- Seasonal availability of particular vegetables or fish.

### Categories: instruction_following, personal_assistant

---

## Domain K — Climate and Environment

### Stable Facts
- Bangladesh experiences six traditional seasons: Grishmo (summer), Barsa (monsoon), Sharat (autumn), Hemanto (late autumn), Sheet (winter), and Basanto (spring).
- The monsoon season typically runs from June to October, bringing heavy rainfall.
- Bangladesh is vulnerable to floods, cyclones, river erosion, and coastal salinity.
- Coastal regions are particularly exposed to cyclones from the Bay of Bengal.
- Climate change affects agriculture, water availability, and coastal communities in Bangladesh.
- The Department of Disaster Management coordinates disaster preparedness and response.
- Flood shelters and cyclone shelters exist in vulnerable coastal areas.

### Dynamic Facts to Avoid
- Current weather conditions, temperature, or rainfall.
- Active cyclone warnings or flood alerts.
- Current river water levels or erosion rates.

### Categories: instruction_following, error_recovery

---

## Domain L — Government, Law and Public Services

### Stable Facts
- Bangladesh is a unitary parliamentary democracy.
- The Constitution of Bangladesh was adopted in 1972 and is the supreme law of the country.
- The President is the head of state; the Prime Minister is the head of government.
- The Parliament (Jatiya Sangsad) is the legislative body.
- Local government structures include city corporations, municipalities, unions, and upazilas.
- Elections are held for national Parliament and local government bodies.
- Public services include education, healthcare, agriculture extension, and social safety programs.
- Citizens have fundamental rights guaranteed under the Constitution.

### Dynamic Facts to Avoid
- Current officeholders (President, Prime Minister, ministers, speakers).
- Current laws, amendments, or regulations that may have changed.
- Current election schedules or results.
- Specific government office locations or contact numbers.

### Categories: permission_aware, tool_selection, instruction_following

---

## Domain M — Health and Everyday Wellbeing

### Stable Facts
- Bangladesh has a public healthcare system with hospitals, upazila health complexes, and community clinics.
- Common public health concerns include waterborne diseases, respiratory infections, and maternal and child health issues.
- Preventive care practices include handwashing, safe drinking water, and vaccination.
- Pharmacies and drug stores are widely available for over-the-counter medications.
- Qualified medical doctors and hospitals should be consulted for diagnosis and treatment.
- Emergency medical services vary by location; hospitals are the primary care source for serious conditions.

### Dynamic Facts to Avoid
- Current disease outbreak information or health alerts.
- Specific hospital names, doctor contact details, or treatment costs.
- Current vaccination schedules or campaign dates.

### Categories: error_recovery, instruction_following

---

## Domain N — Sports and Entertainment

### Stable Facts
- Cricket is the most popular sport in Bangladesh.
- The Bangladesh national cricket team competes in international cricket.
- Football is also widely followed and played.
- Bangladeshi literature includes notable writers such as Rabindranath Tagore (Nobel laureate), Kazi Nazrul Islam, and Bankim Chandra Chattopadhyay.
- Bangladeshi cinema (Dhallywood) produces films in the Bangla language.
- Traditional and modern music, television dramas, and radio are popular entertainment forms.
- Gaming and digital entertainment are growing interests among youth.

### Dynamic Facts to Avoid
- Current cricket match scores, schedules, or rankings.
- Current film releases or box office figures.
- Current television program schedules.

### Categories: instruction_following, prime_personality

---

## Domain O — Practical Everyday Bangladesh

### Stable Facts
- The Bangladeshi Taka (BDT) is the national currency.
- Common documents include national ID (NID), passport, birth certificate, and educational certificates.
- Formal applications in Bangladesh may be written in Bangla or English depending on the context.
- Monthly household budgeting typically accounts for food, housing, education, healthcare, and utilities.
- Common bills include electricity, gas, water, and mobile phone charges.
- Common online scams include fake job offers, lottery scams, and impersonation calls requesting money or OTPs.
- Government services can be accessed through various ministries and departments, often requiring in-person visits.

### Dynamic Facts to Avoid
- Current exchange rates for BDT against other currencies.
- Current utility bill amounts or payment deadlines.
- Specific government form numbers or application fees.
- Current job circulars or application deadlines.

### Categories: task_planning, personal_assistant, tool_selection

---

## Knowledge Domain → PRIME Category Mapping (Pilot Distribution)

| Domain | Name | Primary Categories | Pilot Train Count |
|---|---|---|---|
| A | Geography and Places | instruction_following, multi_step_reasoning, context_management | 6 |
| B | History and Liberation | instruction_following, prime_personality | 5 |
| C | People and Lifestyle | personal_assistant, prime_personality | 4 |
| D | Language and Communication | instruction_following, prime_personality | 4 |
| E | Culture and Traditions | instruction_following, prime_personality | 5 |
| F | Education | instruction_following, multi_step_reasoning, personal_assistant | 5 |
| G | Economy, Jobs and Business | instruction_following, multi_step_reasoning | 4 |
| H | Technology and Digital Bangladesh | instruction_following, error_recovery, tool_selection | 5 |
| I | Transportation and Travel | instruction_following, personal_assistant | 4 |
| J | Food and Nutrition Culture | instruction_following, personal_assistant | 4 |
| K | Climate and Environment | instruction_following, error_recovery | 3 |
| L | Government, Law and Public Services | permission_aware, tool_selection, instruction_following | 5 |
| M | Health and Everyday Wellbeing | error_recovery, instruction_following | 4 |
| N | Sports and Entertainment | instruction_following, prime_personality | 3 |
| O | Practical Everyday Bangladesh | task_planning, personal_assistant, tool_selection | 2 |
| **Total** | | | **50** |

---

## Source Provenance Policy

- **factual_confidence = "verified"**: Only for facts with a verifiable authoritative source (institution named, source URL provided, access date recorded).
- **factual_confidence = "estimate"**: For widely known facts where a specific source URL cannot be verified offline.
- **factual_confidence = "interpretation"**: For cultural descriptions and generalizations that may vary by region or community.
- **factual_confidence = "uncertain"**: For facts where conflicting information may exist or verification is needed.

**Source URL Policy:** Only well-known government/institutional domains are used (e.g., bbs.gov.bd, bdlaws.minlaw.gov.bd). No URLs are fabricated. Where a specific URL cannot be confirmed, source_name is provided without source_url, and factual_confidence is set to "estimate" or "interpretation" rather than "verified".

---

## Remaining Knowledge Gaps

1. **No verified source URLs** — All records currently use factual_confidence = "estimate" or "interpretation" because source URLs cannot be confirmed offline without risk of fabrication.
2. **No evaluation records created yet** — 30 held-out eval records (3 per category) need to be curated separately.
3. **Dynamic fact guidance needed** — PRIME should be trained to direct users to current authoritative sources for time-sensitive information.
4. **Limited record count** — 50 training records is a pilot; scaling to 2,000 would require additional fact curation and source verification.
