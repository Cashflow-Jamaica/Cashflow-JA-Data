import requests
from bs4 import BeautifulSoup
import pandas as pd
from typing import Dict, List
import logging
from datetime import datetime
from tabulate import tabulate

class JSETradeQuotes:
    '''Class to scrape real-time stock data from the Jamaica Stock Exchange (JSE) from Trading Quotes URL'''

    def __init__(self):
        '''intialize object class with key attributes'''
        
        # handles logging for errors and/or debugging info
        self.logger = logging.getLogger(__name__)

        # specify which url to scrape data from
        self.base_url = "https://www.jamstockex.com/trading/trade-quotes/"

        # headers to mimic browser requests (avoids being identified as a bot)
        self.headers = {
            'User-Agent': 
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

    

    def fetch_page(self) -> str:
        '''fetch the HTML content of the webpage'''

        try:
            # sends GET request
            response = requests.get(self.base_url, headers=self.headers)
            response.raise_for_status()

            # returns raw HTML as str
            return response.text

        # logs any errors during the request
        except requests.RequestException as e:
            self.logger.error(f"Error fetching webpage: {str(e)}")
            raise

    def parse_html(self, html_content: str) -> Dict[str, pd.DataFrame]:
        '''Parses the HTML content to extract stock data'''

        # intialize 
        ordinary_shares = []
        preference_shares = []
        
        try:
            soup = BeautifulSoup(html_content, 'html.parser')

            # find all tables
            ordinary_section = soup.find(string="ORDINARY SHARES")
            preference_section = soup.find(string="PREFERENCE SHARES")

            # add table to list of tables
            if ordinary_section:
                ordinary_table = ordinary_section.find_next('table')
                ordinary_shares = self._extract_table_data(ordinary_table)

            if preference_section:
                preference_table = preference_section.find_next('table')
                preference_shares = self._extract_table_data(preference_table)

            # combine both types of shares into one DataFrame
            all_shares = ordinary_shares + preference_shares
            return pd.DataFrame(all_shares)

        except Exception as e:
            self.logger.error(f"Error parsing HTML: {str(e)}")
            raise

    def _extract_table_data(self, table) -> List[Dict]:
        '''Extract rows of data from a JSE table element'''

        # intialize
        data = []

        try:
            # gets the stock symbol
            for row in table.find('tbody').find_all('tr'):
                cells = row.find_all('td')

                # skips the row if no symbol exists
                symbol_cell = cells[1].find('a')
                if not symbol_cell:
                    continue

                row_data = {
                    'SYMBOL': symbol_cell.text.strip(),
                    'VOLUME': cells[7].text.strip(),
                    "TODAY'S RANGE ($)": cells[8].text.strip(),
                    'CLOSING ASK ($)': cells[6].text.strip(),
                    'LAST TRADED PRICE ($)': cells[2].text.strip()
                }

                data.append(row_data)

        except Exception as e:
            self.logger.error(f"Error extracting table data: {str(e)}")
            raise

        return data

    def clean_data(self, df: pd.DataFrame) -> pd.DataFrame:
        '''Clean data representation for readibility'''

        # handle base case (empty dataframe)
        if df.empty:
            return df

        # clean volume
        df['VOLUME'] = pd.to_numeric(
            df['VOLUME'].str.replace(',', ''),
            errors='coerce'
        )

        # clean price columns
        price_columns = ['CLOSING ASK ($)', 'LAST TRADED PRICE ($)']
        for col in price_columns:
            df[col] = pd.to_numeric(
                df[col].str.replace(',', '').str.replace('$', ''),
                errors='coerce'
            )

        return df

    def display_stocks(self, df: pd.DataFrame):
        '''Displays stock data for improved UX '''
        
        # sort by symbol
        df = df.sort_values('SYMBOL')

        # format volume with comma separators
        df['VOLUME'] = df['VOLUME'].apply(
            lambda x: f"{x:,.0f}" if pd.notnull(x) else "N/A")

        # format price columns
        price_columns = ['CLOSING ASK ($)', 'LAST TRADED PRICE ($)']
        for col in price_columns:
            df[col] = df[col].apply(
                lambda x: f"${x:,.2f}" if pd.notnull(x) else "N/A")

        print("\nJSE Stock Information - Generated:",
              datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        print("-" * 120)
        print(tabulate(df, headers='keys', tablefmt='grid', showindex=False))
        print(f"\nTotal Stocks Listed: {len(df)}")
        print(
            f"Total Volume: {df['VOLUME'].str.replace(',', '').astype(float).sum():,.0f}")