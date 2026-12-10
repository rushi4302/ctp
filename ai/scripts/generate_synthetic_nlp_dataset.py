#!/usr/bin/env python3
"""Generate the fixed, explicitly synthetic multilingual NLP experiment set."""

import argparse
import csv
import hashlib
import json
import random
import re
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

SEED = 42017
LANGUAGE_COUNTS = {"en": 116, "hi": 117, "hinglish": 117}
LABELS = [
    "Pothole",
    "Garbage",
    "Streetlight",
    "Drainage / Sewage",
    "Flooding / Waterlogging",
    "Road damage",
    "Other civic issues",
]

PLACES = {
    "en": ["near my building", "on the main road", "beside the bus stop", "near the school gate", "at the market entrance", "on the lane behind the clinic", "near the society entrance", "along the footpath", "at the junction", "beside the public garden", "near the local shops", "on the service road"],
    "hi": ["खराड़ी के पास", "वाघोली के पास", "विमान नगर के पास", "लोहेगाँव के पास", "धानोरी के पास", "बस स्टॉप के पास", "स्कूल के गेट के पास", "बाज़ार के पास", "क्लिनिक के पीछे वाली गली के पास", "सोसाइटी के प्रवेश द्वार के पास", "फुटपाथ के पास", "सर्विस रोड के पास"],
    "hinglish": ["Kharadi ke paas", "Wagholi ke paas", "Viman Nagar ke paas", "Lohegaon ke paas", "Dhanori ke paas", "bus stop ke paas", "school gate ke paas", "market ke paas", "clinic ke peeche wali lane ke paas", "society gate ke paas", "footpath ke paas", "service road ke paas"],
}
TIMES = {
    "en": ["since yesterday", "for three days", "for about a week", "since the last rain", "for several weeks", "since Monday", "for two days", "for a month", "since last weekend", "for many days", "since early morning", "for over a week"],
    "hi": ["कल", "तीन दिन", "करीब एक हफ्ते", "पिछली बारिश के बाद", "कई हफ्तों", "सोमवार", "दो दिन", "एक महीने", "पिछले सप्ताहांत", "कई दिनों", "आज सुबह", "दो सप्ताह"],
    "hinglish": ["kal", "teen din", "lagbhag ek hafte", "pichhli baarish ke baad", "kai hafton", "Monday", "do din", "ek mahine", "last weekend", "kaafi dinon", "aaj subah", "do weeks"],
}

# Ten distinct sentence frames per label and language. Context slots vary within
# each frame; the held-out template groups therefore do not share a frame with
# training. Every row remains marked synthetic in both CSV and manifest.
FRAMES = {
"Pothole": {
"en": ["There is a deep pothole {place}; it has been there {time} and {impact}.", "A large road crater {place} is still unfixed {time}; {impact}.", "Drivers keep hitting a pothole {place}. It has remained {time}, so {impact}.", "Please inspect the pothole {place}; {impact} and it has not been repaired {time}.", "The road has a dangerous hole {place} {time}; {impact}.", "A broken patch has opened into a pothole {place}, causing {impact} {time}.", "Two-wheelers are at risk from the pothole {place}; it has been open {time} and {impact}.", "The pavement has sunk into a deep hole {place}. {impact}; this has continued {time}.", "A pothole has formed {place}; {impact} and the road remains unsafe {time}.", "Could the road team fill the deep pothole {place}? {impact}; it has stayed this way {time}."],
"hi": ["{place} पर सड़क में गहरा गड्ढा है; यह {time} से है और {impact}।", "{place} पर बड़ा गड्ढा अभी तक नहीं भरा गया; {time} से {impact}।", "लोग {place} पर गड्ढे से टकरा रहे हैं। यह {time} से खुला है, इसलिए {impact}।", "कृपया {place} वाले गड्ढे की जाँच करें; {impact} और {time} से मरम्मत नहीं हुई।", "{place} पर सड़क में खतरनाक छेद है; {time} से {impact}।", "{place} पर सड़क का टूटा हिस्सा गड्ढा बन गया है; {time} से {impact}।", "{place} पर गड्ढे से दोपहिया वाहन वालों को खतरा है; {time} से {impact}।", "{place} पर सड़क धँसकर गहरा गड्ढा बन गई है। {impact}; यह समस्या {time} से है।", "{place} पर गड्ढा हो गया है; {time} से सड़क असुरक्षित है और {impact}।", "कृपया {place} पर गहरा गड्ढा भरवाएँ। {impact}; यह {time} से ऐसा ही है।"],
"hinglish": ["{place} par road mein deep pothole hai; {time} se hai aur {impact}.", "{place} par bada gaddha abhi tak fill nahi hua; {time} se {impact}.", "Log {place} par pothole se takra rahe hain. Ye {time} se open hai, isliye {impact}.", "Please {place} wale gaddhe ko check karein; {impact} aur {time} se repair nahi hua.", "{place} par road mein dangerous hole hai; {time} se {impact}.", "{place} par road ka broken patch pothole ban gaya; {time} se {impact}.", "{place} par gaddhe se two-wheeler walon ko risk hai; {time} se {impact}.", "{place} par road dhans kar deep hole ban gayi. {impact}; problem {time} se hai.", "{place} par pothole ban gaya; road unsafe hai aur {time} se {impact}.", "Please {place} ka deep pothole fill karwa dein. {impact}; ye {time} se aisa hi hai."]},
"Garbage": {
"en": ["Uncollected garbage is piling up {place} {time}; {impact}.", "Waste bags have been left {place} {time}, and {impact}.", "The rubbish heap {place} has not been cleared {time}; {impact}.", "Please arrange a waste pickup {place}; garbage has remained {time} and {impact}.", "Overflowing bins are spilling trash {place} {time}; {impact}.", "People have dumped household waste {place}; it has stayed {time} and {impact}.", "The collection point is full of garbage {place} {time}, which means {impact}.", "Plastic and food waste are scattered {place}; {impact} and no one has cleared it {time}.", "A pile of refuse blocks the area {place}; it has built up {time} and {impact}.", "Could sanitation workers clear the garbage {place}? {impact}; it has not been collected {time}."],
"hi": ["{place} पर कचरा जमा हो रहा है; {time} से सफाई नहीं हुई और {impact}।", "{place} पर कचरे की थैलियाँ {time} से पड़ी हैं और {impact}।", "{place} पर कचरे का ढेर {time} से नहीं उठाया गया; {impact}।", "कृपया {place} पर कचरा उठाने की व्यवस्था करें; {time} से कचरा पड़ा है और {impact}।", "{place} पर डिब्बे भरकर कचरा बाहर फैल रहा है; {time} से {impact}।", "{place} पर लोगों ने घरेलू कचरा फेंका है; यह {time} से पड़ा है और {impact}।", "{place} का कचरा संग्रह स्थान भरा हुआ है; {time} से {impact}।", "{place} पर प्लास्टिक और खाने का कचरा फैला है; {impact} और {time} से सफाई नहीं हुई।", "{place} पर कचरे का ढेर रास्ता रोक रहा है; {time} से बढ़ा है और {impact}।", "कृपया {place} पर सफाई कर्मचारियों से कचरा उठवाएँ; {time} से नहीं उठा और {impact}।"],
"hinglish": ["{place} par uncollected garbage jama ho raha hai; {time} se cleaning nahi hui aur {impact}.", "{place} par waste bags {time} se pade hain aur {impact}.", "{place} ka rubbish pile {time} se clear nahi hua; {impact}.", "Please {place} par waste pickup arrange karein; garbage {time} se pada hai aur {impact}.", "{place} par bins overflow hokar trash bahar aa raha hai; {time} se {impact}.", "Logon ne {place} par household waste dump kiya; {time} se pada hai aur {impact}.", "{place} ka collection point garbage se full hai; {time} se {impact}.", "{place} par plastic aur food waste faila hai; {impact} aur {time} se clear nahi hua.", "{place} par refuse ka pile rasta block kar raha hai; {time} se badh raha hai aur {impact}.", "Please sanitation team se {place} ka garbage clear karwa dein; {time} se pickup nahi hua aur {impact}."]},
"Streetlight": {
"en": ["The streetlight {place} is not working {time}; {impact}.", "A lamp post has gone dark {place}; it has stayed off {time} and {impact}.", "There is no working street lamp {place} {time}, so {impact}.", "Please repair the streetlight {place}; it has been out {time} and {impact}.", "The road becomes very dark because the streetlight {place} is broken {time}; {impact}.", "Several street lamps are off {place} {time}, leaving {impact}.", "The light near the crossing {place} keeps failing; it has been unreliable {time} and {impact}.", "A damaged streetlight leaves the path dark {place}; {impact} and it has not been fixed {time}.", "The lamp beside the road {place} stopped lighting {time}; {impact}.", "Could the electrical team check the streetlight {place}? It is still off {time} and {impact}."],
"hi": ["{place} की स्ट्रीट लाइट {time} से काम नहीं कर रही; {impact}।", "{place} का लैम्प पोस्ट बंद है; {time} से नहीं जला और {impact}।", "{place} पर {time} से कोई स्ट्रीट लाइट नहीं जल रही, इसलिए {impact}।", "कृपया {place} की स्ट्रीट लाइट ठीक करें; {time} से बंद है और {impact}।", "{place} पर स्ट्रीट लाइट खराब होने से सड़क अँधेरी रहती है; {time} से {impact}।", "{place} की कई स्ट्रीट लाइट बंद हैं; {time} से {impact}।", "{place} के मोड़ की लाइट बार-बार बंद हो रही है; {time} से ठीक से नहीं जलती और {impact}।", "खराब स्ट्रीट लाइट से {place} का रास्ता अँधेरा है; {impact} और {time} से मरम्मत नहीं हुई।", "{place} का सड़क किनारे वाला लैम्प {time} से नहीं जल रहा; {impact}।", "कृपया बिजली विभाग {place} की स्ट्रीट लाइट जाँचे; {time} से बंद है और {impact}।"],
"hinglish": ["{place} ki streetlight {time} se work nahi kar rahi; {impact}.", "{place} ka lamp post dark hai; {time} se off hai aur {impact}.", "{place} par {time} se koi working street lamp nahi, isliye {impact}.", "Please {place} ki streetlight repair karein; {time} se band hai aur {impact}.", "{place} par streetlight kharab hone se road dark rehti hai; {time} se {impact}.", "{place} ki kai street lamps off hain; {time} se {impact}.", "{place} ke crossing wali light baar-baar fail hoti hai; {time} se issue hai aur {impact}.", "Broken streetlight se {place} ka path dark hai; {impact} aur {time} se fix nahi hua.", "{place} ka roadside lamp {time} se light nahi de raha; {impact}.", "Please electrical team {place} ki streetlight check kare; {time} se off hai aur {impact}."]},
"Drainage / Sewage": {
"en": ["Sewage is overflowing from the drain {place} {time}; {impact}.", "A blocked sewer is sending dirty water onto the footpath {place}; this has continued {time} and {impact}.", "The drain is clogged {place} and wastewater is backing up {time}; {impact}.", "Please clear the sewage line {place}; overflow has continued {time} and {impact}.", "Dirty drain water is flowing across the lane {place} {time}; {impact}.", "The manhole is overflowing with sewage {place}; it has not stopped {time} and {impact}.", "Wastewater is bubbling out of a blocked drain {place} {time}, causing {impact}.", "There is a sewage leak from the roadside drain {place}; {impact} and it remains {time}.", "The drainage channel is blocked {place}; sewage has backed up {time} and {impact}.", "Could the sanitation team inspect the overflowing drain {place}? {impact}; it has persisted {time}."],
"hi": ["{place} की नाली से गंदा पानी बह रहा है; {time} से और {impact}।", "{place} पर जाम सीवर का पानी फुटपाथ पर आ रहा है; {time} से समस्या है और {impact}।", "{place} की नाली बंद है और गंदा पानी वापस भर रहा है; {time} से {impact}।", "कृपया {place} की सीवर लाइन साफ करें; {time} से पानी बह रहा है और {impact}।", "{place} की गली में नाली का गंदा पानी बह रहा है; {time} से {impact}।", "{place} का मैनहोल सीवर से भरकर बह रहा है; {time} से नहीं रुका और {impact}।", "{place} पर बंद नाली से गंदा पानी बाहर निकल रहा है; {time} से {impact}।", "{place} की सड़क किनारे वाली नाली से सीवर रिस रहा है; {impact} और {time} से जारी है।", "{place} का ड्रेनेज चैनल बंद है; {time} से सीवर वापस भर रहा है और {impact}।", "कृपया {place} की उफनती नाली की जाँच करें; {impact} और समस्या {time} से है।"],
"hinglish": ["{place} ki drain se sewage overflow ho raha hai; {time} se aur {impact}.", "{place} par blocked sewer ka dirty water footpath par aa raha; {time} se issue hai aur {impact}.", "{place} ki naali jam hai aur wastewater back up ho raha; {time} se {impact}.", "Please {place} ki sewage line clear karein; {time} se overflow hai aur {impact}.", "{place} ki lane mein drain ka dirty water flow ho raha; {time} se {impact}.", "{place} ka manhole sewage se overflow ho raha; {time} se nahi ruka aur {impact}.", "{place} par blocked drain se wastewater bahar aa raha; {time} se {impact}.", "{place} ke roadside drain se sewage leak ho raha; {impact} aur {time} se continue hai.", "{place} ka drainage channel block hai; {time} se sewage back up hai aur {impact}.", "Please {place} ki overflowing drain inspect karein; {impact} aur problem {time} se hai."]},
"Flooding / Waterlogging": {
"en": ["Rainwater is standing across the road {place} {time}; {impact}.", "Waterlogging has covered the lane {place}; it has remained {time} and {impact}.", "The road is flooded after rain {place} {time}, making {impact}.", "Please remove the stagnant rainwater {place}; it has collected {time} and {impact}.", "A low spot on the road is full of rainwater {place} {time}; {impact}.", "Floodwater is blocking the route {place}; it has not drained {time} and {impact}.", "Rainwater has pooled around the crossing {place} {time}; {impact}.", "The stormwater is not draining from the street {place}; {time} of waterlogging means {impact}.", "Vehicles are moving through standing water {place}; it has lasted {time} and {impact}.", "Could the team clear the waterlogged road {place}? {impact}; water has remained {time}."],
"hi": ["{place} की सड़क पर बारिश का पानी जमा है; {time} से और {impact}।", "{place} की गली में पानी भर गया है; {time} से जमा है और {impact}।", "{place} पर बारिश के बाद सड़क डूब गई है; इससे {impact} और यह {time} से है।", "कृपया {place} पर जमा बारिश का पानी निकालें; {time} से रुका है और {impact}।", "{place} की सड़क के निचले हिस्से में पानी भरा है; {time} से {impact}।", "{place} पर बाढ़ का पानी रास्ता रोक रहा है; {time} से निकला नहीं और {impact}।", "{place} के चौराहे पर बारिश का पानी जमा है; {time} से {impact}।", "{place} की सड़क से बारिश का पानी नहीं निकल रहा; जलभराव {time} से है और {impact}।", "{place} पर वाहन जमा पानी से गुजर रहे हैं; यह {time} से है और {impact}।", "कृपया {place} की जलभराव वाली सड़क साफ करें; {impact} और पानी {time} से भरा है।"],
"hinglish": ["{place} ki road par rainwater jama hai; {time} se aur {impact}.", "{place} ki lane mein waterlogging hai; {time} se paani bhara hai aur {impact}.", "{place} par rain ke baad road flood ho gayi; {impact} aur {time} se aisa hai.", "Please {place} par stagnant rainwater remove karein; {time} se jama hai aur {impact}.", "{place} ki road ke low spot par paani bhara hai; {time} se {impact}.", "{place} par floodwater route block kar raha; {time} se drain nahi hua aur {impact}.", "{place} ke crossing par rainwater pool hua hai; {time} se {impact}.", "{place} ki street se stormwater drain nahi ho raha; {time} se waterlogging hai aur {impact}.", "Vehicles {place} par standing water se ja rahe; {time} se hai aur {impact}.", "Please {place} ki waterlogged road clear karein; {impact} aur paani {time} se bhara hai."]},
"Road damage": {
"en": ["The road surface is cracked {place} {time}; {impact}.", "Broken asphalt is spreading along the lane {place}; it has been unrepaired {time} and {impact}.", "The pavement is uneven and damaged {place}; {time} of this has caused {impact}.", "Please repair the damaged road section {place}; cracks have remained {time} and {impact}.", "A section of tarmac has broken away {place} {time}; {impact}.", "The road edge is crumbling {place}; it has worsened {time} and {impact}.", "Loose road material and cracks are present {place}; {impact} and the damage remains {time}.", "The surface has collapsed in patches {place} {time}, which makes {impact}.", "Road damage has left a rough, uneven stretch {place}; {time} later, {impact}.", "Could the road crew resurface the damaged stretch {place}? {impact}; it has been rough {time}."],
"hi": ["{place} की सड़क की सतह में दरारें हैं; {time} से और {impact}।", "{place} की गली में डामर टूट रहा है; {time} से मरम्मत नहीं हुई और {impact}।", "{place} का फुटपाथ ऊबड़-खाबड़ और क्षतिग्रस्त है; इससे {impact} और समस्या {time} से है।", "कृपया {place} की क्षतिग्रस्त सड़क ठीक करें; {time} से दरारें हैं और {impact}।", "{place} पर सड़क की परत टूट गई है; {time} से {impact}।", "{place} की सड़क का किनारा टूट रहा है; {time} से खराब हुआ और {impact}।", "{place} पर सड़क की सामग्री उखड़ी हुई है और दरारें हैं; {impact}, यह {time} से है।", "{place} पर सड़क कई जगह धँस गई है; {time} से {impact}।", "{place} की सड़क खराब और ऊबड़-खाबड़ हो गई है; {time} से {impact}।", "कृपया {place} की खराब सड़क की मरम्मत करें; {impact} और यह {time} से खुरदरी है।"],
"hinglish": ["{place} ki road surface par cracks hain; {time} se aur {impact}.", "{place} ki lane mein asphalt toot raha hai; {time} se repair nahi hua aur {impact}.", "{place} ka pavement uneven aur damaged hai; isse {impact} aur issue {time} se hai.", "Please {place} ka damaged road section repair karein; cracks {time} se hain aur {impact}.", "{place} par road ka tarmac toot gaya; {time} se {impact}.", "{place} ki road edge crumble ho rahi; {time} se worse hui aur {impact}.", "{place} par loose road material aur cracks hain; {impact}, damage {time} se hai.", "{place} par surface kai jagah collapse hai; {time} se {impact}.", "{place} ka road stretch rough aur uneven hai; {time} se {impact}.", "Please road crew {place} ka damaged stretch resurface kare; {impact} aur {time} se rough hai."]},
"Other civic issues": {
"en": ["A public bench is broken {place} {time}; {impact}.", "The public tap is damaged {place}; it has not been fixed {time} and {impact}.", "A civic facility needs repair {place}; the problem has continued {time} and {impact}.", "Please inspect the damaged public property {place}; {impact} and it has remained {time}.", "The park gate is stuck and unsafe {place} {time}; {impact}.", "A public sign has fallen {place}; it has been on the ground {time} and {impact}.", "The community facility is not usable {place} {time}; {impact}.", "A damaged railing needs attention {place}; it has remained {time} and {impact}.", "The public toilet door is broken {place}; this has continued {time} and {impact}.", "Could the civic team review this public amenity issue {place}? {impact}; it remains {time}."],
"hi": ["{place} की सार्वजनिक बेंच टूटी हुई है; {time} से और {impact}।", "{place} का सार्वजनिक नल खराब है; {time} से ठीक नहीं हुआ और {impact}।", "{place} की नागरिक सुविधा को मरम्मत चाहिए; {time} से समस्या है और {impact}।", "कृपया {place} की क्षतिग्रस्त सार्वजनिक संपत्ति देखें; {impact} और यह {time} से ऐसी है।", "{place} का पार्क गेट अटक गया है और असुरक्षित है; {time} से {impact}।", "{place} का सार्वजनिक संकेतक गिरा पड़ा है; {time} से और {impact}।", "{place} की सामुदायिक सुविधा उपयोग नहीं हो पा रही; {time} से {impact}।", "{place} की रेलिंग टूटी है और मरम्मत चाहिए; {time} से है और {impact}।", "{place} के सार्वजनिक शौचालय का दरवाज़ा टूटा है; {time} से {impact}।", "कृपया {place} की सार्वजनिक सुविधा की समस्या देखें; {impact} और यह {time} से बनी है।"],
"hinglish": ["{place} ki public bench broken hai; {time} se aur {impact}.", "{place} ka public tap damaged hai; {time} se fix nahi hua aur {impact}.", "{place} ki civic facility ko repair chahiye; issue {time} se hai aur {impact}.", "Please {place} ki damaged public property inspect karein; {impact} aur {time} se aisi hai.", "{place} ka park gate stuck aur unsafe hai; {time} se {impact}.", "{place} ka public sign gir gaya hai; {time} se ground par hai aur {impact}.", "{place} ki community facility use nahi ho pa rahi; {time} se {impact}.", "{place} ki railing damaged hai aur attention chahiye; {time} se hai aur {impact}.", "{place} ke public toilet ka door broken hai; {time} se {impact}.", "Please civic team {place} ki public amenity issue review kare; {impact} aur {time} se hai."]}}

IMPACTS = {
"Pothole": {"en": ["drivers swerve to avoid it", "two-wheelers can lose balance", "the hole can damage vehicle tyres", "people have to step into traffic", "children cannot cross safely", "the uneven edge is hard to see at night", "vehicles brake suddenly", "the lane becomes unsafe", "rainwater hides its depth", "wheelchairs cannot pass smoothly", "the road surface keeps breaking", "nearby residents report unsafe travel"], "hi": ["वाहन इसे बचाकर निकलते हैं", "दोपहिया वाहन का संतुलन बिगड़ सकता है", "गड्ढे से टायर खराब हो सकते हैं", "लोगों को ट्रैफिक में उतरना पड़ता है", "बच्चे सुरक्षित पार नहीं कर पाते", "रात में इसका किनारा दिखना मुश्किल है", "वाहनों को अचानक ब्रेक लगाना पड़ता है", "सड़क का यह हिस्सा असुरक्षित है", "बारिश का पानी इसकी गहराई छिपा देता है", "व्हीलचेयर आसानी से नहीं निकल पाती", "सड़क की सतह और टूट रही है", "आसपास के लोगों को सफर में खतरा है"], "hinglish": ["drivers ko isse bachkar nikalna padta hai", "two-wheeler ka balance bigad sakta hai", "gaddhe se tyres damage ho sakte hain", "logon ko traffic mein utarna padta hai", "children safely cross nahi kar paate", "raat ko iska edge dikhna mushkil hai", "vehicles ko sudden brake lagana padta hai", "road ka ye stretch unsafe hai", "rainwater iski depth chhupa deta hai", "wheelchair smoothly pass nahi hoti", "road surface aur toot rahi hai", "nearby residents ka travel unsafe hai"]},
"Garbage": {"en": ["a strong smell is affecting nearby homes", "flies and stray animals gather there", "the waste blocks part of the footpath", "people have to walk around the pile", "food waste is attracting pests", "the area looks and feels unhygienic", "plastic is spreading into the drain", "residents cannot use the nearby space", "the overflowing bin is difficult to access", "the pile is growing each day", "children pass close to the waste", "sanitation around the site is worsening"], "hi": ["तेज़ बदबू घरों तक आ रही है", "मक्खियाँ और आवारा जानवर जमा हो रहे हैं", "कचरे से फुटपाथ का हिस्सा बंद है", "लोगों को ढेर के आसपास से जाना पड़ता है", "खाने के कचरे से कीड़े आ रहे हैं", "जगह अस्वच्छ हो गई है", "प्लास्टिक नाली में जा रहा है", "लोग पास की जगह इस्तेमाल नहीं कर पा रहे", "भरा डिब्बा इस्तेमाल करना मुश्किल है", "कचरे का ढेर रोज़ बढ़ रहा है", "बच्चे कचरे के पास से गुजरते हैं", "वहाँ की सफाई बिगड़ रही है"], "hinglish": ["strong smell nearby homes tak aa rahi hai", "flies aur stray animals jama ho rahe hain", "waste se footpath ka hissa block hai", "logon ko pile ke around se jaana padta hai", "food waste se pests aa rahe hain", "area unhygienic ho gaya hai", "plastic drain mein ja raha hai", "residents nearby space use nahi kar pa rahe", "overflowing bin access karna hard hai", "garbage pile har din grow ho raha hai", "children waste ke paas se pass karte hain", "site ki sanitation worse ho rahi hai"]},
"Streetlight": {"en": ["the footpath is dark after sunset", "pedestrians feel unsafe at night", "drivers may not see people crossing", "the junction has poor visibility", "residents avoid walking there after dark", "the dark stretch makes travel difficult", "children return home in poor lighting", "the broken lamp leaves a blind spot", "the crossing is hard to see at night", "nearby homes have no light on the lane", "people cannot see obstacles clearly", "night-time visibility has become poor"], "hi": ["सूरज ढलने के बाद फुटपाथ अँधेरा रहता है", "लोग रात में असुरक्षित महसूस करते हैं", "चालकों को सड़क पार करते लोग नहीं दिख सकते", "चौराहे पर रोशनी कम है", "लोग अँधेरा होने पर वहाँ से चलने से बचते हैं", "अँधेरे रास्ते से आना-जाना मुश्किल है", "बच्चे कम रोशनी में घर लौटते हैं", "बंद लाइट से रास्ते पर अँधेरा हिस्सा बन गया है", "रात में सड़क पार करना मुश्किल है", "गली में घरों के पास रोशनी नहीं है", "लोग रास्ते की रुकावटें साफ नहीं देख पाते", "रात में दृश्यता कम हो गई है"], "hinglish": ["sunset ke baad footpath dark rehta hai", "log raat mein unsafe feel karte hain", "drivers ko crossing par log dikh nahi sakte", "junction par visibility kam hai", "log andhera hone ke baad wahan chalne se bachte hain", "dark stretch se travel difficult hai", "children low light mein ghar aate hain", "band lamp se lane mein blind spot ban gaya hai", "raat ko crossing dekhna mushkil hai", "nearby homes ke lane mein light nahi hai", "log obstacles clearly nahi dekh paate", "night visibility poor ho gayi hai"]},
"Drainage / Sewage": {"en": ["the smell is spreading along the street", "dirty water is making the footpath unhygienic", "people have to step around sewage", "the blocked outlet is backing up further", "the overflow is close to homes", "mosquitoes are gathering near the stagnant drain", "the wastewater is reaching the road", "pedestrians cannot pass without contact", "the manhole area is unsafe to approach", "the drain is no longer carrying wastewater", "the lane needs urgent sanitation", "the spill is affecting nearby shops"], "hi": ["गली में दुर्गंध फैल रही है", "गंदे पानी से फुटपाथ अस्वच्छ है", "लोगों को सीवर के पानी से बचकर चलना पड़ता है", "बंद नाली में पानी और भर रहा है", "गंदा पानी घरों के पास है", "रुकी नाली के पास मच्छर जमा हैं", "गंदा पानी सड़क तक आ रहा है", "पैदल लोग बिना संपर्क के नहीं निकल सकते", "मैनहोल के पास जाना असुरक्षित है", "नाली गंदा पानी नहीं निकाल पा रही", "गली की तुरंत सफाई जरूरी है", "रिसाव से आसपास की दुकानों पर असर है"], "hinglish": ["bad smell poori lane mein fail rahi hai", "dirty water se footpath unhygienic hai", "logon ko sewage se bachkar chalna padta hai", "blocked outlet mein paani back up ho raha hai", "overflow homes ke paas hai", "stagnant drain ke paas mosquitoes hain", "wastewater road tak aa raha hai", "pedestrians contact ke bina pass nahi ho sakte", "manhole ke paas jaana unsafe hai", "drain wastewater carry nahi kar rahi", "lane ko urgent sanitation chahiye", "spill nearby shops ko affect kar raha hai"]},
"Flooding / Waterlogging": {"en": ["vehicles cannot pass through safely", "pedestrians have to walk through standing water", "the water is entering nearby driveways", "two-wheelers are struggling to cross", "the route is blocked for some residents", "the water is not draining away", "children cannot use the road safely", "the pooled water covers the lane markings", "traffic is slowing near the junction", "the low-lying stretch is difficult to cross", "the water is spreading toward nearby homes", "people are taking a longer route"], "hi": ["वाहन सुरक्षित रूप से नहीं निकल पा रहे", "पैदल लोगों को जमा पानी से गुजरना पड़ता है", "पानी पास के घरों के प्रवेश तक पहुँच रहा है", "दोपहिया वाहन पार नहीं कर पा रहे", "कुछ लोगों का रास्ता बंद हो गया है", "पानी निकल नहीं रहा है", "बच्चे सड़क का सुरक्षित उपयोग नहीं कर पा रहे", "जमा पानी सड़क के निशान ढक रहा है", "चौराहे के पास ट्रैफिक धीमा है", "नीचा हिस्सा पार करना मुश्किल है", "पानी घरों की ओर फैल रहा है", "लोगों को लंबा रास्ता लेना पड़ रहा है"], "hinglish": ["vehicles safely pass nahi kar pa rahe", "pedestrians ko standing water se jaana padta hai", "paani nearby driveways tak aa raha hai", "two-wheelers cross karne mein struggle kar rahe hain", "kuch residents ka route block hai", "paani drain nahi ho raha", "children road safely use nahi kar pa rahe", "pooled water lane markings cover kar raha hai", "junction ke paas traffic slow hai", "low-lying stretch cross karna hard hai", "paani nearby homes ki taraf fail raha hai", "logon ko longer route lena pad raha hai"]},
"Road damage": {"en": ["vehicles are jolting over the broken surface", "the cracked section is spreading", "pedestrians are avoiding the uneven edge", "the damaged asphalt is coming loose", "water collects in the damaged patches", "the lane is difficult for cycles to use", "the rough surface is slowing traffic", "the road edge may collapse further", "the stretch is unsafe for small vehicles", "the repair is needed before damage expands", "the surface is hard to cross in a wheelchair", "nearby access is becoming difficult"], "hi": ["टूटे हिस्से से वाहन उछलते हैं", "सड़क की दरारें बढ़ रही हैं", "लोग ऊबड़-खाबड़ किनारे से बचते हैं", "टूटा डामर उखड़ रहा है", "खराब हिस्सों में पानी भरता है", "साइकिल से इस गली में चलना कठिन है", "खुरदरी सड़क से ट्रैफिक धीमा है", "सड़क का किनारा और धँस सकता है", "छोटे वाहनों के लिए रास्ता असुरक्षित है", "क्षति बढ़ने से पहले मरम्मत चाहिए", "व्हीलचेयर से सड़क पार करना मुश्किल है", "पास के घरों तक पहुँचना कठिन हो रहा है"], "hinglish": ["broken surface par vehicles jolt karte hain", "road ki cracks badh rahi hain", "log uneven edge avoid karte hain", "damaged asphalt nikal raha hai", "broken patches mein paani jama hota hai", "cycle se lane use karna difficult hai", "rough surface traffic slow kar rahi hai", "road edge aur collapse ho sakti hai", "small vehicles ke liye stretch unsafe hai", "damage badhne se pehle repair chahiye", "wheelchair se cross karna mushkil hai", "nearby access difficult hota ja raha hai"]},
"Other civic issues": {"en": ["residents cannot use the facility as intended", "the broken part could injure someone", "older people have difficulty using the amenity", "the public space is becoming inaccessible", "the damage is getting worse with use", "the issue affects people visiting the park", "the facility needs a safe repair", "nearby residents have reported inconvenience", "the damaged fixture blocks access", "the amenity is not usable right now", "people are having to avoid the area", "the public facility needs attention"], "hi": ["लोग सुविधा का सही उपयोग नहीं कर पा रहे", "टूटा हिस्सा किसी को चोट पहुँचा सकता है", "बुज़ुर्गों को सुविधा इस्तेमाल करने में कठिनाई है", "सार्वजनिक जगह तक पहुँचना मुश्किल है", "उपयोग से नुकसान बढ़ रहा है", "पार्क आने वाले लोगों पर असर है", "सुविधा की सुरक्षित मरम्मत जरूरी है", "आसपास के लोगों को परेशानी हुई है", "खराब सामान रास्ता रोक रहा है", "अभी इस सुविधा का उपयोग नहीं हो पा रहा", "लोगों को उस जगह से बचना पड़ रहा है", "सार्वजनिक सुविधा पर ध्यान देना जरूरी है"], "hinglish": ["residents facility ko sahi tarah use nahi kar pa rahe", "broken part kisi ko hurt kar sakta hai", "older people ko amenity use karne mein problem hai", "public space tak access difficult ho raha hai", "use se damage worse ho raha hai", "park visitors par issue ka impact hai", "facility ki safe repair zaroori hai", "nearby residents ko inconvenience hui hai", "damaged fixture access block kar raha hai", "amenity abhi usable nahi hai", "logon ko area avoid karna pad raha hai", "public facility ko attention chahiye"]}}

def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())

def generate():
    rng = random.Random(SEED)
    rows = []
    for label in LABELS:
        for language, target in LANGUAGE_COUNTS.items():
            frames = FRAMES[label][language]
            # Keep eight complete frame groups for train and one each for
            # validation/test. Allocation is near 80/10/10 without splitting
            # a template family across partitions.
            counts = [12, 12, 12, 12, 12, 11, 11, 11, 11 if target == 116 else 12, 12]
            for frame_idx, count in enumerate(counts):
                # Use each context component at most once per frame group so
                # rows are not one-word variants of an otherwise identical sentence.
                places = PLACES[language][:]; times = TIMES[language][:]
                impacts = IMPACTS[label][language][:]
                rng.shuffle(places); rng.shuffle(times); rng.shuffle(impacts)
                for variant, (place, time, impact) in enumerate(zip(places[:count], times[:count], impacts[:count])):
                    frame = frames[frame_idx].replace("{place} पर", "{place}").replace("{place} par", "{place}")
                    text = frame.format(place=place, time=time, impact=impact)
                    rows.append({
                        "text": text,
                        "label": label,
                        "language": language,
                        "group_id": f"{label}|{language}|frame_{frame_idx:02d}",
                        "is_synthetic": "true",
                        "split": "train" if frame_idx < 8 else ("validation" if frame_idx == 8 else "test"),
                    })
    rng.shuffle(rows)
    return rows

def duplicate_audit(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["label"], row["language"]), {"train": [], "validation": [], "test": []})[row["split"]].append(row["text"])
    max_heldout_similarity = 0.0
    max_within_heldout_similarity = 0.0
    for parts in groups.values():
        heldout = parts["validation"] + parts["test"]
        for train_text in parts["train"]:
            for heldout_text in heldout:
                max_heldout_similarity = max(max_heldout_similarity, SequenceMatcher(None, train_text.casefold(), heldout_text.casefold(), autojunk=False).ratio())
        for split in ("validation", "test"):
            values = parts[split]
            for i, left in enumerate(values):
                for right in values[i + 1:]:
                    max_within_heldout_similarity = max(max_within_heldout_similarity, SequenceMatcher(None, left.casefold(), right.casefold(), autojunk=False).ratio())
    return max_heldout_similarity, max_within_heldout_similarity

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="ai/nlp/dataset/civic_complaints_synthetic_v1.csv")
    args = parser.parse_args()
    rows = generate()
    normalized = [normalize(row["text"]) for row in rows]
    if len(rows) != 2450 or len(set(normalized)) != len(normalized):
        raise SystemExit(f"Expected 2,450 unique examples; got {len(rows)} rows, {len(set(normalized))} unique")
    group_split = {}
    for row in rows:
        previous = group_split.setdefault(row["group_id"], row["split"])
        if previous != row["split"]:
            raise SystemExit("A template group crossed data splits")
    max_cross_similarity, max_heldout_similarity = duplicate_audit(rows)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader(); writer.writerows(rows)
    counts = Counter((r["label"], r["language"]) for r in rows)
    split_counts = Counter(r["split"] for r in rows)
    manifest = {
        "dataset": "civic_complaints_synthetic_v1",
        "is_synthetic": True,
        "source": "Deterministic local template and context generation; no citizen submissions or external dataset used.",
        "seed": SEED,
        "total_examples": len(rows),
        "labels": LABELS,
        "language_counts_per_label": {label: {lang: counts[(label, lang)] for lang in LANGUAGE_COUNTS} for label in LABELS},
        "split_counts": dict(split_counts),
        "split_method": "Group split by label-language-template frame: frames 00-07 train, 08 validation, 09 test; no group crosses splits.",
        "exact_duplicates": 0,
        "near_duplicate_review": {
            "method": "SequenceMatcher character similarity, compared within each label-language pair; train-to-held-out and within validation/test partitions.",
            "max_train_to_heldout_similarity": round(max_cross_similarity, 4),
            "max_within_validation_or_test_similarity": round(max_heldout_similarity, 4),
            "interpretation": "Synthetic template groups do not cross splits. Lexical/context words are reused across partitions, so this is held-out synthetic evaluation, not an independent real-world estimate.",
        },
        "sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
    }
    manifest_path = output.with_name(output.stem + "_manifest.json")
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"csv": str(output), "manifest": str(manifest_path), "rows": len(rows), "splits": dict(split_counts), "sha256": manifest["sha256"]}, indent=2))

if __name__ == "__main__":
    main()
