import copy
GOOD={"objective":"Ask for an appointment and confirm a day.","prerequisites":["greetings"],"difficulty":"a1","steps":[
 {"type":"comprehension_check","prompt":"What does the speaker want?","sentence":1,"context":"Bonjour, je voudrais prendre rendez-vous.","expected":"to make an appointment","accepted_alternatives":["an appointment","book an appointment"],"grading":"accepted_alternatives","rationale":"prendre rendez-vous = make an appointment","hints":["Look at the last two words."],"help_kn":"ಭೇಟಿ ಎಂದರೆ rendez-vous"},
 {"type":"explanation","prompt":"Polite requests","sentence":1,"explanation":"Je voudrais is a polite way to ask for something."},
 {"type":"guided_practice","prompt":"Complete the sentence.","sentence":1,"context":"Bonjour, je ________ prendre rendez-vous.","expected":"voudrais","grading":"exact","rationale":"polite request pattern","hints":["The polite way to say I would like."]},
 {"type":"independent_production","prompt":"Ask whether Thursday morning is possible.","sentence":2,"expected":"Est-ce que jeudi matin est possible ?","grading":"rubric","rubric":["names Thursday","asks if possible"],"rationale":"reuse the pattern","hints":["Reuse sentence two."]},
 {"type":"swiss_transfer","prompt":"A régie proposes a time in this invented scene. What time?","context":"« Jeudi à quatorze heures, ça vous convient ? »","explanation":"Invented scene, not a real office.","expected":"Thursday at 2 pm","accepted_alternatives":["Thursday 2pm"],"grading":"accepted_alternatives","rationale":"quatorze heures is 14:00","hints":["quatorze is fourteen"]}],
 "review_items":[{"skill_id":"polite_request","prompt":"Ask politely for an appointment on Friday.","target":"Je voudrais prendre rendez-vous vendredi.","accepted_alternatives":[]}]}
FULL={"sentence":None,"context":None,"explanation":None,"expected":None,"accepted_alternatives":[],"grading":None,"rubric":[],"rationale":None,"hints":[]}
for st in GOOD["steps"]:
    st.pop("help_kn",None); st.pop("help_en",None)
    for k,v in FULL.items(): st.setdefault(k,v)
for r in GOOD["review_items"]: r.setdefault("accepted_alternatives",[])
