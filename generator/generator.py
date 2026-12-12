#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import random
import tempfile
import subprocess
import os
import gzip
from xml.dom import minidom
import cairosvg
from datetime import date

class Generator:
    available_parameters = {
        'combo': [0, 300],
        'triangle': [1, 450],
        'rect': [2, 600],
        'ellipse': [3, 600],
        'circle': [4, 1200],
        'rotatedrect': [5, 600],
        'beziers': [6, 400],
        'rotatedellipse': [7, 600],
        'polygon': [8, 600],}

    def __init__(self):
        retries = Retry(
            total=2,
            backoff_factor=1,
            status_forcelist=(429, 500, 502, 503, 504),
            raise_on_status=False,
        )
        with requests.Session() as session:
            session.mount('https://', HTTPAdapter(max_retries=retries))
            cards = self.fetch_metadata(session, 'cards')
            self.packs = self.fetch_metadata(session, 'packs')['data']

        self.cards = cards['data']
        self.image_url_template = cards['imageUrlTemplate'].replace('{code}', '{0}')

        # Note: Also update useNrdb.ts on frontend!!
        self.formats = { \
            'standard': \
                self.packs_in_cycles([ \
                    'system-gateway', \
                    'elevation', \
                    'ashes', \
                    'borealis', \
                    'liberation', \
                    'vantage-point', \
                ]), \
            'neo': \
                self.packs_in_cycles([ \
                    'system-gateway', \
                    'elevation', \
                    'ashes', \
                    'borealis', \
                    'liberation', \
                    'vantage-point', \
                ]), \
            'startup': \
                self.packs_in_cycles([ \
                    'system-gateway', \
                    'elevation', \
                    'vantage-point', \
                ]),
            }

        # Daily puzzle start dates must mirror site/server/api/current_daily_puzzle.js
        # eternal: 2022-03-05, standard/neo/startup: 2024-01-13
        self.daily_start_dates = {
            'eternal': date(2022, 3, 5),
            'standard': date(2024, 1, 13),
            'neo': date(2024, 1, 13),
            'startup': date(2024, 1, 13),
        }

    @staticmethod
    def fetch_metadata(session, resource):
        response = session.get(f'https://netrunnerdb.com/api/2.0/public/{resource}', timeout=30)
        response.raise_for_status()
        return response.json()

    def packs_in_cycles(self, cycle_codes):
        return [p['code'] for p in self.packs if p['cycle_code'] in cycle_codes]

    def get_daily_index(self, format='eternal', on_date=None):
        """Return the daily index (days since start) for the given format.
        Mirrors logic in site/server/api/current_daily_puzzle.js.
        """
        if on_date is None:
            on_date = date.today()
        start = self.daily_start_dates.get(format)
        if start is None:
            raise ValueError('Format not found.')
        return (on_date - start).days

    def get_random_card(self, format='eternal'):
        return random.choice(self.cards.filter(lambda c: (c['pack_code'] in self.formats[format])))

    def fetch_card_image(self, card, target_filepath):
        if 'image_url' in card.keys():
            url = card['image_url']
        else:
            url = self.image_url_template.format(card['code'])

        try:
            response = requests.get(url, headers={'User-Agent': 'gordianbla-generator/1.0'}, timeout=30)
            response.raise_for_status()
            with open(target_filepath, 'wb') as f:
                f.write(response.content)
        except Exception:
            raise Exception(f"Fetching image for {card['title']} failed.")

    def generate_puzzle(self, card, puzzle_filepath, thumbnail_filepath=None, mode=None):
        if not mode:
            mode = random.choice(list(self.available_parameters.keys()))

        mode_nr, n = self.available_parameters[mode]

        _, temp_input_filepath = tempfile.mkstemp(suffix=".jpg")
        _, temp_puzzle_filepath = tempfile.mkstemp(suffix=".svg")

        self.fetch_card_image(card, temp_input_filepath)

        subprocess.run([
            'primitive', '-i', temp_input_filepath, '-o', temp_puzzle_filepath,
            '-m', str(mode_nr), '-n', str(n), '-v',
        ], check=True)

        with open(temp_puzzle_filepath, 'r+') as infile:
            lines = infile.readlines()
            lines.insert(0, f'<!--\nTitle: {card["title"]}\nNRDB ID: {card["code"]}\nMode: {mode_nr} {mode}\nn: {n}\n-->\n')
            with gzip.open(puzzle_filepath, 'wb') as outfile:
                outfile.write(bytearray('\n'.join(lines), encoding="utf-8"))

        if thumbnail_filepath:
            self.generate_thumbnail(puzzle_filepath, mode, thumbnail_filepath)

        os.remove(temp_input_filepath)
        os.remove(temp_puzzle_filepath)

    def generate_thumbnail(self, gz_filepath, mode, thumbnail_filepath):
        if (mode == 'circles'):
            level1elements = 20
        elif (mode == 'beziers'):
            level1elements = 15
        else:
            level1elements = 10

        _, temp_thumb_svg_filepath = tempfile.mkstemp(suffix=".svg")
        with minidom.parse(gzip.open(gz_filepath, 'r')) as dom:
            svgElements = dom.childNodes[1].childNodes[3]
            # Every other child node is empty because of linebreaks in the svg
            for n in range(len(svgElements.childNodes)-1, level1elements*2+1, -1):
                svgElements.removeChild(svgElements.childNodes[n])

            with open(temp_thumb_svg_filepath, 'w') as outfile:
                dom.writexml(outfile)
        cairosvg.svg2png(url=temp_thumb_svg_filepath, write_to=thumbnail_filepath)
        os.remove(temp_thumb_svg_filepath)
