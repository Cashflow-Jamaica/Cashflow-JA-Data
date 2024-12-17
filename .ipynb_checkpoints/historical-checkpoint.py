import pandas as pd
import requests
from bs4 import BeautifulSoup
import re
import json
import logging

class JSEInstruments:
    '''Class to scrape historical (time series) stock data from the Jamaica Stock Exchange (JSE) from Instruments URL'''

    def __init__(self, stock_map_path: str = 'stock_map.csv'):
        '''intialize object class with key attributes (dataframe, headers, etc)'''

        # handles logging for errors and/or debugging info
        self.logger = logging.getLogger(__name__)

        # define base url for stock instruments
        self.base_url = 'https://www.jamstockex.com/trading/instruments/?instrument='

        # headers to mimic browser requests (avoids being identified as a bot)
        self.headers = {
            'User-Agent': 
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }

        # intialize dataFrame to hold scraped stock data
        self.instruments_df = pd.DataFrame(columns=['Symbol', 'Ticker', 'Timestamp (Unix)', 'Price (USD)'])

        # load stock map csv
        try:
            self.stock_map = pd.read_csv(stock_map_path)
        except Exception as e:
            self.logger.error(f"Failed to load stock map: {e}")
            raise
        
                

    def _scrape_web(self, symbol: str, ticker: str) -> pd.DataFrame:
        '''Scrape stock data for specific instrument'''

        # define url for specific stock
        instrument_url = f"{self.base_url}{ticker}"
        self.logger.info(f"Scraping data for {symbol} from {instrument_url}")
        
        
        try:
            # GET request to scrape web content into a string
            response = requests.get(instrument_url, headers=self.headers)
            response.raise_for_status()
        
        except requests.RequestException as e:
            self.logger.error(f"Request failed for {symbol}: {e}")
            return pd.DataFrame()

        # Parse HTML and extract data
        soup = BeautifulSoup(response.text, 'html.parser')
        stock_data = self._extract_stock_data(soup)
    
        if not stock_data:
            self.logger.warning(f"No data found for {symbol}")
            return pd.DataFrame()

        return self._build_dataframe(symbol, ticker, stock_data)


    def _extract_stock_data(self, soup: BeautifulSoup) -> list:
        '''Extract stock price data from JavaScript section of the HTML soup.'''

        # intialize regex pattern to extract the "data" array from the JavaScript
        pattern = r"series: \[\{.*?data: (\[\[.*?\]\]).*?\}\]"
        
        # find all script tags in the parsed HTML
        scripts = soup.find_all('script')

        # loop through script tags to find stock price data
        for script in scripts:
            if "type: 'column'" in script.text and "data" in script.text:
                match = re.search(pattern, script.text, re.DOTALL)
                if match:
                   
                    # parse the extracted JSON-like string into a Python list
                    try:
                        return json.loads(match.group(1))

                    # error handling and logging
                    except json.JSONDecodeError as e:
                        self.logger.error(f"Error decoding JSON: {e}")
                        return []
                        
        # return an empty list if no valid data is found
        return []

    def _build_dataframe(self, symbol: str, ticker: str, stock_data: list) -> pd.DataFrame:
        '''Convert stock data into a structured DataFrame'''

        # seperate timestamp and price pairs into columns
        timestamps = [data[0] for data in stock_data]
        prices = [data[1] for data in stock_data]

        # find number of time series data points for specific stock
        instances = len(prices)

        # build and return dataFrame with the extracted data
        return pd.DataFrame({
            'Symbol': [symbol] * instances, # copies symbol val for every data point instance in time series
            'Ticker': [ticker] * instances, # copies ticker val for every data point instance in time series
            'Timestamp (Unix)': timestamps,
            'Price (USD)': prices
        })

    
    def retrieve_stock_data(self, output_file: str = 'historical.csv'):
        '''Concatenate historical data for all stock instruments into one csv file'''

        # iterate over every stock instrument in the stock map DataFrame
        for _, row in self.stock_map.iterrows():
            symbol, ticker = row['Symbol'], str(row['Ticker'])
            self.logger.info(f"Scraping data for {symbol} with Ticker ID: {ticker}...")

            # scrape web data for the current stock
            stock_df = self._scrape_web(symbol, ticker)

            # append the scraped data to the main DataFrame
            if not stock_df.empty:
                self.instruments_df = pd.concat([self.instruments_df, stock_df], ignore_index=True)
            else:
                self.logger.warning(f"No data found for {symbol}")


        # save aggregated dataframe to csv file
        self.instruments_df.to_csv(output_file, index=False)
        self.logger.info(f"Data extraction complete. Saved to {output_file}")