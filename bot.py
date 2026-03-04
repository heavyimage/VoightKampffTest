import subprocess
import logging
import time
from datetime import datetime
from random import choice
import html

from mastodon import Mastodon
from bs4 import BeautifulSoup

import tracery
from tracery.modifiers import base_english

from common import load, testload

HASHTAG_INTERVAL = 30
HASHTAGS = []
SLEEP_BEFORE_POST = 5
DELETE_BY = 7

RULES = {
    # Thanks to stochaztic for working out pronoun agreement!
    # https://gist.github.com/stochaztic/bd7f766d61846ec9f80ded1ccc5ce920

    "malePronouns": [ "[they:he][theirs:his][their:his][them:him]" ],
    "femalePronouns": [ "[they:she][theirs:hers][their:her][them:her]" ],
    "pluralPronouns": [ "[they:they][theirs:theirs][their:their][them:them]" ],

    # The root form is mostly queries with the ocasional "quip" or *action*
    "origin": ["#query#", "#query#", "#query#", "#query#", "#query#",
               "\"#quip#\"", "*#actions#*"],

    # Simple actions done by those administering VK tests in the film
    "actions": ["Measures blush response", "Tinkers with dials", 
                "Takes a long slow drag", "Studies readouts", 
                "Grins disarmingly", "Readouts jump", "The machine breathes"],

    # simple quips by those administring VK tests in the film
    "quip": ["Don't move.", "We call it Voight Kampff for short.", 
             "One one eight seven at Hundertwasser...", "Nice place?", 
             "Doesn't make any difference what desert...it's completely hypothetical.", 
             "Maybe you're fed up, maybe you want to be by yourself.. who knows.", 
             "Know what #animal.a# is?", 
             "Same thing.", 
             "In answer to your query, they're written down for me.  It's a test, designed to provoke an emotional response.", 
             "Shall we continue?", 
             "It's too bright in here.", "It won't affect the test.", 
             "I'm going to ask you a series of questions. Just relax and answer them as simply as you can.", 
             "Remember that? You ever tell anybody that?", 
             "Okay, bad joke. I made a bad joke.", 
             "You're not a replicant. Go home, okay? No really, I'm sorry. Go home."],

    # A query is an intro and a story
    "query": ["#intro#  #story#"],

    # intros just set up the story that is designed to provoke a response; they
    # can also be empty.
    "intro": [
            "Last question.", 
            "Reaction time is a factor in this.",
            "Please pay attention.",
            "Now, answer as quickly as you can.", 
            "Just answer the questions, please --", 
            "Think carefully:", 
            "Please look directly into the machine.", 
            "", "", "", "", "", "", "", "", "", ""],

    # The 4 key types of stories
    "story": [
        "#person_situation# #person_meta_context# #person_action# #person_question#",
        "#animal_situation# #animal_meta_context# #animal_action# #animal_question#",
        "#event_situation# #event_meta_context# #event_action# #event_question#",
        "#object_situation# #object_meta_context# #object_action# #object_question#"],

    # Person situations involve a provocative experience with another person
    "person_situation": [
            "You become pregnant by a man#malePronouns# who runs off with your #spouse#.",
            "You've got a little boy#malePronouns#.",
            "You've got a little girl#femalePronouns#.",
            "You're playing chess with your #person#.",
            "You and your #person# snuck into an empty building through a basement window.",
            "You're at a piano lesson with your teacher#malePronouns#.",
            "You're at a piano lesson with your teacher#femalePronouns#.",
            "Your coworker#malePronouns# is chosen for a promotion instead of you.",
            "Your coworker#femalePronouns# is chosen for a promotion instead of you.",
            "You've started develop a sexual attraction to your coworker#malePronouns#.",
            "You've started develop a sexual attraction to your coworker#femalePronouns#.",
            "You catch your #spouse# with another man#malePronouns#.",
            "You catch your #spouse# with another woman#femalePronouns#.",
            "You see a homeless person#malePronouns# begging for money.",
            "You see a homeless person#femalePronouns# begging for money.",
            "You see a terrified woman#femalePronouns# running through the street.",
            "You see a terrified man#malePronouns# running through the street.",
            "Your #person# is dying.",
            ],

    "person_context": [
            "#generic_context#",
            "#they.capitalize# shows you #their# #crawler# collection, plus the killing jar.",
            "#they.capitalize# shows you #their# expensive artificial #animal#.",
            "#they.capitalize# shows you #their# favorite #emotional_place#.",
            "Does #they# remind you of someone?",
            "#they.capitalize# smiles like your #person#.",
            "#they.capitalize# seems #feeling#.",
            "You remember seeing #them# in a dream once.",
            "You don't know if it's #them# or Tyrell's niece.",
            "#they.capitalize# is older than you remember.",
            "#they.capitalize# is sicker than you remember.",
            "#they.capitalize# is cruel like your #person#."],

    "person_action": [
            "#generic_action#",
            "#they.capitalize# showed you #theirs#, but when it got to be your turn you chickened and ran.",
            "You realize you #strong_emotion# #them#.",
            "You decide to end things with your #spouse#.",
            "You wonder if everyone is like this.",
            "You wonder if everyone feels like this.",
            "You go to a bar and drink for hours.",
            "You want to go home and watch old black and white movies.",
        ],

    "person_question": [
            "#generic_question#",
            "#generic_question#",
            "#generic_question#",
            "Do you trust them?",
            "Why do you look up to #them#?",
            "Tell me what you like about them?",
            "Why wouldn't you confront #them#?",
        ],

    # These only really work if the animal is suffering so "but you're not helping" makes sense;
    # maybe I need to organize these into better narrative catagories eg struggling animal situation etc
    "animal_situation": [
            "You’re in a desert walking along in the sand when all of the sudden you look down, and you see #animal.a#.",
            "You remember the #crawler# that lived in a bush outside your window.",
            "You think of #animal.a# dying in #emotional_place.a#.",
            "You have a dream about buying #animal.a#.",
            "You have a dream about a wild #animal#.",
            "You recall the pet #animal# you had as a child.",
        ],

    "animal_context": [
            "#generic_context#",
            "It’s crawling toward you.",
            "It moves towards you, in slow motion.",
            "You wonder how old it is.",
            "You wonder if it's lost.",
            "It lays on its back, its belly baking in the hot sun, beating its legs trying to turn itself over, but it can’t, not without your help.",
            "#color.capitalize#ish body, #color# legs.",
            "Or was it a spider?  You watched her build a web that whole summer.  Then one day there was a big egg...",
            "You reach down, you flip it over on its back.",
            "You wonder what it's like to decompose."
        ],

    "animal_action": [
            "#generic_action#",
            "But you're are not helping."
        ],

    "animal_question": [
            "#generic_question#",
            "#generic_question#",
            "#generic_question#",
            "Have you ever harmed an animal?",
            "Have you ever wanted to own a pet?",
            "How do animals make you feel?",
            "Does it remind you of someone?",
            "Do you think animals are capable of suffering?",
        ],

    # events
    "event_situation": [
            "You remember getting an errection in front of the class",
            "You're worried about the future.",
            "You're watching a stage play.",
            "You're watching television.",
            "It's your birthday.",
            "You're in #emotional_place.a#",
            "You're reading a magazine.",
            "You're in #emotional_place.a#.",
            "You're having a dream.",
            "You have a nightmare about failing to jump between rooftops.",
            "You have a panic attack.",
            "You see someone#malePronouns# getting jumped on a train.",
            "You see someone#femalePronouns# getting jumped on a train.",
            "You remember being caught up in the bombing like it was yesterday.",
            "You're eating at a restaurant alone.",
            "You're visiting a new city but you get separated from your friends.",
            "You're at a bar, down in the Fourth Sector.",
            "You're in a strange decaying building.",
            "You're skinny dipping in a lake with a lover.",
            "You're listening to your favorite song.",
            "You're at your #person#'s funeral.",
            "You see a beautiful woman being chased through the streets by an armed man",
            "You're #emotional_experience# for the first time.",
            "You're in a kitchen cooking with your #person#.",
            "An accident at work puts you in the hospital.",
            "You're stuck somewhere familiar.",
            "You decide to visit the family cemetary plot.",
            "You see a pool of dried blood in an alleyway when you're coming home.",
            "You're traveling in a foreign country.",
            "You're in your childhood #emotional_place#.",
            "You meet your #person# at a bar downtown.",
            "You're on a train late at night.",
            "You're at the vets, putting down your childhood pet.",
            "You imagine yourself hovering over the city.",
            "You imagine living in a building infested with #crawler#s.",
            "You find a knife buried under the floorboards.",
            "You catch your reflection in a mirror.",
            "A banquet is in progress; the entrée consists of boiled #animal# stuffed with rice.  The guests are enjoying an appetizer of raw #animal.s#."
        ],

    "event_context": [
            "#generic_context#",
            "You can't stop thinking about visiting #emotional_place.a# from your childhood.",
            "You see #crawler.a#'s nest.",
        ],

    "event_action": [
            "#generic_action#",
            "You want to leave.",
            "You want to stay forever.",
            "It's good to be back, isn't it?",
            "It's like #emotional_experience# for the first time."
        ],

    "event_question": [
            "#generic_question#",
            "#generic_question#",
            "#generic_question#",
            "How did you get here?",
            "How will you be able to escape?",
            "When was the last time you were here?",
            "What does it all mean to you?"
        ],

    # Objects:
    "object_situation": [
            "You come across #object.a#.",
            "Your #person# gives you #object.a#.",
            "You recieve #object.a# for christmas from your #person#.",
            "You find #object.a# abandoned on the street.",
            "You can't stop thinking about #object.a#.",
            "You see #object.a# at a store, just out of reach.",
            "You're burying #object.a# in the ground."
        ],

    "object_context": [
            "#generic_context#",
            "You show it to your #person#.",
            "Your #person# likes it so much, #they# hangs it on your bedroom wall.",
            "You're worried your #person# will take it from you.",
            "You wish you could keep it safe forever.",
            "You're worried you're going to break it.",
            "It reminds you of happier days spent at your #emotional_place#."
            "It reminds you of something.",
        ],

    "object_action": [
            "#generic_action#",
            "You decide to destroy it.",
            "You comission the creation of a duplicate.",
            "You realize that it's very comforting.",
            "You wish everyone could tell how important it was to you.",
            "It reminds you of your childhood.",
            "You wonder if it will have the same value to your children.",
        ],

    "object_question": [
            "#generic_question#",
            "#generic_question#",
            "#generic_question#",
            "If you could save one object from your home, what would it be?",
            "What was your most prized posession in childhood?",
            "What would happen if you lost it?"
        ],

    # finally, a vocab of terms used in some of the other tests
    "generic_context": [
            "Suddenly you realize there’s a #crawler# crawling on your arm.",
            "Suddenly you remember your #person#'s face.",
            "You start to sweat.",
            "Suddenly, no one around you can understand what you're saying.",
            "You smell something intoxicating.",
            "You could really go for some noodles",
            "It smells like an old #emotional_place#.",
            "It smells like your #person#.",
            "You hear distant music.",
            "It feels like you're drowning.",
            "It reminds you of your #person#.",
            "You feel #feeling#."
        ],

    "generic_action": [
            "You decide to #emotional_event#.",
            "You look away.",
            "You laugh unexpectedly.",
            "You think of going north.",
            "You want to feel safe again.",
            "You wish you could leave Earth.",
            #"You wish you could go to #emotional_place.a#.",
            "Suddenly you're reminded of #emotional_place.a#."
        ],

    "generic_question": [
            "But what if it was the only way to feed a starving child?",
            "Can you play any instruments?", 
            "Describe in single words, only the good things that come into your mind about your #person#.",
            "Did you ever run away as a child?",
            "Do you consider yourself reliable?", 
            "Do you ever worry about the consequences of your actions?",
            "Do you think the rules apply to you?",
            "Do you want to have children?",
            "Have you endured more trauma than you've caused?",
            "How do you think someone else would have reacted?",
            "How does that make you feel? #feeling.capitalize#?",
            "How does your perfect future apepar to you?",
            "How often do you cheat at games?",
            "How well do you handle uncertainty?",
            "How do you respond to authority?",
            "When did you start to struggle to control your anger?",
            "If you could travel anywhere, where would you go?",
            "If you found out you were going to die today, would you have any regrets?",
            "What are you most afraid of?",
            "What did you imagine was hiding under your bed as a child?."
            "Do you ever feel like people are laughing at you behind your back?",
            "What do you do when you're #feeling#?",
            "What do you want instead?",
            "What else do you remember about your childhood?",
            "What is your favorite color?",
            "What is your favorite smell?",
            "Why does it never stop raining?",
            "What piece of music does this remind you of?",
            "What was it like #emotional_experience# for the first time?",
            "What's it like to live in fear?",
            "When was the last time you were truely happy?",
            "Where are all your friends?",
            "Where did it all go wrong?",
            "Who do you trust?",
            "Painful to live in fear, isn't it?",
            "Why are you feeling so #feeling#?",
            "Why do you think your #person# abandoned you?",
            "Why don't #menwomen# seem to like you?",
            "Why is that?",
            "Where do you see yourself in five years?",
            "Where do you go when you're #feeling#?",
        ],

    "strong_emotion": ["hate", "love", "fear", "despise"],
    "object": ["full-page nude photo of a girl", "#animal#-skin wallet", "#color# toy car", "#color# toy sailboat", "collection of old photographs", "expensive bottle of whiskey", "rusty nail", "#animal# skull", "old record", "camera", "piano", "important painting", "heirloom", "gun", "old clothes", "sheet music", "mirror", "#color# ball", "#color# toy #animal#"],
    "animal": ["dog", "oyster", "butterfly", "calf", "tortoise", "horse", "owl", "cat", "turtle", "snake", "fish", "butterfly", "bear", "dove", "chicken", "tiger"],
    "crawler": ["cockroach", "butterfly", "mosquito", "fly", "wasp", "scorpion", "ant", "spider"],
    "emotional_place": ["dream", "fantasy", "playground", "church", "home", "school", "river", "ocean", "stable", "barn", "forest", "favorite cafe", "trail", "bedroom", "doctor's office", "cramped cell", "hospital", "country house", "room", "library", "temple", "favorite restaurant", "favorite bar", "desert"],
    "emotional_experience": ["having sex", "getting drunk", "leaving for the off-world colonies", "kissing someone", "being lied to", "telling a lie", "experiencing loss", "breaking someone's heart", "falling in love"],
    "emotional_event": ["get an abortion", "get married", "get a tattoo", "find your spouse", "go travelling", "move to another city", "consider talking to someone about this."],
    "feeling": ["afraid", "warm", "cold", "hot", "hollow", "empty", "paralyzed", "betrayed", "ill-at-ease", "trapped", "livid", "furious", "upset", "curious", "devastated", "hated", "loved", "lonely"],
    "color": ["beige", "black", "brown", "green", "grey", "maroon", "drab", "orange", "red", "silver", "tan", "blue", "white", "yellow"],


    # people
    "spouse": ["wife#femalePronouns#", "husband#malePronouns#", "partner#femalePronouns#", "partner#malePronouns#"],
    "person": ["mother#femalePronouns#", "aunt#femalePronouns#",
               "neice#femalePronouns#", "cousin#malePronouns#",
               "cousin#femalePronouns#", "father#malePronouns#",
               "brother#malePronouns#", "sister#femalePronouns#",
               "#spouse#",
               "grandfather#malePronouns#", "grandmother#femalePronouns#", 
               "best friend#malePronouns#", "best friend#femalePronouns#"],
    "menwomen": ["men#malePronouns#", "women#femalePronouns#"],

    # Meta contexts -- not much to look at but set up the struture of the queries
    "object_meta_context": [" ",
                            " ",
                            "#object_context#",
                            "#object_context#",
                            "#object_context#",
                            "#object_context# #object_context#",
                            "#object_context# Then #object_context#"],

    "event_meta_context": [" ",
                           "#event_context#",
                           "#event_context#",
                           "#event_context#",
                           "#event_context# #event_context#",
                           "#event_context# Then #event_context#"],

    "animal_meta_context": [" ",
                            "#animal_context#",
                            "#animal_context#",
                            "#animal_context#",
                            "#animal_context# #animal_context#",
                            "#animal_context# Then #animal_context#"],

    "person_meta_context": [" ",
                            "#person_context#",
                            "#person_context#",
                            "#person_context#",
                            "#person_context# #person_context#",
                            "#person_context# Then #person_context#"],

}

# Load remote lists


def main():
    """ entry point """

    # build gammar
    grammar = tracery.Grammar(RULES)
    grammar.add_modifiers(base_english)

    # generate the title!
    for i in range(1, 101):
        msg = grammar.flatten("#origin#").strip()
        print(i, msg)

if __name__ == "__main__":
    main()
