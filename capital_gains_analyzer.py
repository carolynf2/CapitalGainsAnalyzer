import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Tuple, Optional
from dataclasses import dataclass
from enum import Enum
import json

class TransactionType(Enum):
    BUY = "buy"
    SELL = "sell"
    DIVIDEND = "dividend"
    SPLIT = "split"
    MERGER = "merger"

class TaxLotMethod(Enum):
    FIFO = "fifo"  # First In, First Out
    LIFO = "lifo"  # Last In, First Out
    SPECIFIC_ID = "specific_id"  # Specific identification
    AVERAGE_COST = "average_cost"  # Average cost basis

class AccountType(Enum):
    TAXABLE = "taxable"
    TRADITIONAL_IRA = "traditional_ira"
    ROTH_IRA = "roth_ira"
    COMPANY_401K = "401k"

@dataclass
class TaxLot:
    symbol: str
    shares: float
    cost_basis_per_share: float
    purchase_date: date
    lot_id: str
    account_type: AccountType = AccountType.TAXABLE

@dataclass
class CapitalGain:
    symbol: str
    shares_sold: float
    sale_price_per_share: float
    cost_basis_per_share: float
    sale_date: date
    purchase_date: date
    gain_loss: float
    is_long_term: bool
    wash_sale_adjustment: float = 0.0
    account_type: AccountType = AccountType.TAXABLE

class CapitalGainsAnalyzer:
    def __init__(self, db_path: str = "capital_gains.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path)
        self.create_tables()
    
    def create_tables(self):
        """Create database tables for capital gains tracking"""
        cursor = self.conn.cursor()
        
        # Transactions table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                transaction_type TEXT NOT NULL,
                shares REAL NOT NULL,
                price_per_share REAL NOT NULL,
                total_amount REAL NOT NULL,
                transaction_date DATE NOT NULL,
                fees REAL DEFAULT 0.0,
                account_type TEXT DEFAULT 'taxable',
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Tax lots table (for tracking specific purchase lots)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tax_lots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                shares REAL NOT NULL,
                original_shares REAL NOT NULL,
                cost_basis_per_share REAL NOT NULL,
                purchase_date DATE NOT NULL,
                lot_id TEXT NOT NULL UNIQUE,
                account_type TEXT DEFAULT 'taxable',
                is_closed BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Realized gains table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS realized_gains (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                shares_sold REAL NOT NULL,
                sale_price_per_share REAL NOT NULL,
                cost_basis_per_share REAL NOT NULL,
                sale_date DATE NOT NULL,
                purchase_date DATE NOT NULL,
                gain_loss REAL NOT NULL,
                is_long_term BOOLEAN NOT NULL,
                wash_sale_adjustment REAL DEFAULT 0.0,
                tax_lot_id TEXT,
                account_type TEXT DEFAULT 'taxable',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Wash sale tracking table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS wash_sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                sale_date DATE NOT NULL,
                loss_amount REAL NOT NULL,
                disallowed_loss REAL NOT NULL,
                replacement_purchase_date DATE,
                is_resolved BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Tax optimization recommendations table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tax_recommendations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                recommendation_type TEXT NOT NULL,
                current_position REAL NOT NULL,
                suggested_action TEXT NOT NULL,
                potential_tax_savings REAL,
                deadline_date DATE,
                priority_score REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        self.conn.commit()
    
    def add_transaction(self, symbol: str, transaction_type: TransactionType, 
                       shares: float, price_per_share: float, 
                       transaction_date: str, fees: float = 0.0,
                       account_type: AccountType = AccountType.TAXABLE,
                       notes: str = None) -> int:
        """Add a transaction to the database"""
        cursor = self.conn.cursor()
        
        total_amount = shares * price_per_share + fees
        
        cursor.execute('''
            INSERT INTO transactions (
                symbol, transaction_type, shares, price_per_share, 
                total_amount, transaction_date, fees, account_type, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            symbol, transaction_type.value, shares, price_per_share,
            total_amount, transaction_date, fees, account_type.value, notes
        ))
        
        transaction_id = cursor.lastrowid
        
        # If it's a buy transaction, create tax lots
        if transaction_type == TransactionType.BUY:
            self._create_tax_lot(symbol, shares, price_per_share, 
                               transaction_date, account_type)
        
        # If it's a sell transaction, calculate realized gains
        elif transaction_type == TransactionType.SELL:
            self._process_sale(symbol, shares, price_per_share, 
                             transaction_date, account_type)
        
        self.conn.commit()
        return transaction_id
    
    def _create_tax_lot(self, symbol: str, shares: float, cost_basis_per_share: float,
                       purchase_date: str, account_type: AccountType):
        """Create a new tax lot for tracking cost basis"""
        cursor = self.conn.cursor()
        
        lot_id = f"{symbol}_{purchase_date}_{datetime.now().strftime('%H%M%S')}"
        
        cursor.execute('''
            INSERT INTO tax_lots (
                symbol, shares, original_shares, cost_basis_per_share,
                purchase_date, lot_id, account_type
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            symbol, shares, shares, cost_basis_per_share,
            purchase_date, lot_id, account_type.value
        ))
    
    def _process_sale(self, symbol: str, shares_sold: float, sale_price: float,
                     sale_date: str, account_type: AccountType,
                     tax_lot_method: TaxLotMethod = TaxLotMethod.FIFO):
        """Process a sale transaction and calculate realized gains"""
        cursor = self.conn.cursor()
        
        # Get available tax lots for this symbol
        cursor.execute('''
            SELECT id, shares, cost_basis_per_share, purchase_date, lot_id
            FROM tax_lots 
            WHERE symbol = ? AND account_type = ? AND shares > 0 AND is_closed = FALSE
            ORDER BY purchase_date ASC
        ''', (symbol, account_type.value))
        
        tax_lots = cursor.fetchall()
        
        if not tax_lots:
            raise ValueError(f"No tax lots available for {symbol}")
        
        remaining_shares_to_sell = shares_sold
        
        for lot_id, lot_shares, cost_basis, purchase_date_str, lot_identifier in tax_lots:
            if remaining_shares_to_sell <= 0:
                break
            
            shares_from_lot = min(remaining_shares_to_sell, lot_shares)
            purchase_date = datetime.strptime(purchase_date_str, '%Y-%m-%d').date()
            sale_date_obj = datetime.strptime(sale_date, '%Y-%m-%d').date()
            
            # Calculate gain/loss
            gain_loss = shares_from_lot * (sale_price - cost_basis)
            
            # Determine if long-term (held > 1 year)
            holding_period = (sale_date_obj - purchase_date).days
            is_long_term = holding_period > 365
            
            # Check for wash sale
            wash_sale_adjustment = self._check_wash_sale(
                symbol, sale_date_obj, gain_loss, account_type
            )
            
            # Record realized gain
            cursor.execute('''
                INSERT INTO realized_gains (
                    symbol, shares_sold, sale_price_per_share, cost_basis_per_share,
                    sale_date, purchase_date, gain_loss, is_long_term,
                    wash_sale_adjustment, tax_lot_id, account_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                symbol, shares_from_lot, sale_price, cost_basis,
                sale_date, purchase_date_str, gain_loss, is_long_term,
                wash_sale_adjustment, lot_identifier, account_type.value
            ))
            
            # Update tax lot
            new_shares = lot_shares - shares_from_lot
            cursor.execute('''
                UPDATE tax_lots 
                SET shares = ?, is_closed = ?
                WHERE id = ?
            ''', (new_shares, new_shares == 0, lot_id))
            
            remaining_shares_to_sell -= shares_from_lot
        
        if remaining_shares_to_sell > 0:
            raise ValueError(f"Insufficient shares to sell. Missing {remaining_shares_to_sell} shares")
    
    def _check_wash_sale(self, symbol: str, sale_date: date, 
                        gain_loss: float, account_type: AccountType) -> float:
        """Check for wash sale violations and calculate disallowed loss"""
        if gain_loss >= 0:  # No wash sale on gains
            return 0.0
        
        cursor = self.conn.cursor()
        
        # Check for purchases 30 days before or after sale date
        start_date = sale_date - timedelta(days=30)
        end_date = sale_date + timedelta(days=30)
        
        cursor.execute('''
            SELECT transaction_date, shares 
            FROM transactions 
            WHERE symbol = ? AND transaction_type = 'buy' 
            AND account_type = ? AND transaction_date BETWEEN ? AND ?
            AND transaction_date != ?
        ''', (symbol, account_type.value, start_date.strftime('%Y-%m-%d'),
              end_date.strftime('%Y-%m-%d'), sale_date.strftime('%Y-%m-%d')))
        
        purchases = cursor.fetchall()
        
        if purchases:
            # Wash sale detected - disallow the loss
            disallowed_loss = abs(gain_loss)
            
            cursor.execute('''
                INSERT INTO wash_sales (
                    symbol, sale_date, loss_amount, disallowed_loss
                ) VALUES (?, ?, ?, ?)
            ''', (symbol, sale_date.strftime('%Y-%m-%d'), gain_loss, disallowed_loss))
            
            return disallowed_loss
        
        return 0.0
    
    def calculate_tax_summary(self, tax_year: int) -> Dict[str, Any]:
        """Calculate comprehensive tax summary for a given year"""
        cursor = self.conn.cursor()
        
        start_date = f"{tax_year}-01-01"
        end_date = f"{tax_year}-12-31"
        
        # Get all realized gains for the tax year
        cursor.execute('''
            SELECT symbol, shares_sold, gain_loss, is_long_term, 
                   wash_sale_adjustment, account_type
            FROM realized_gains 
            WHERE sale_date BETWEEN ? AND ?
        ''', (start_date, end_date))
        
        gains_data = cursor.fetchall()
        
        summary = {
            'tax_year': tax_year,
            'short_term_gains': 0.0,
            'short_term_losses': 0.0,
            'long_term_gains': 0.0,
            'long_term_losses': 0.0,
            'wash_sale_adjustments': 0.0,
            'net_short_term': 0.0,
            'net_long_term': 0.0,
            'net_capital_gain_loss': 0.0,
            'transactions_count': len(gains_data),
            'symbols_traded': set(),
            'largest_gain': 0.0,
            'largest_loss': 0.0,
            'taxable_accounts_only': True
        }
        
        for symbol, shares, gain_loss, is_long_term, wash_adjustment, account_type in gains_data:
            summary['symbols_traded'].add(symbol)
            
            # Skip non-taxable accounts for tax calculations
            if account_type != 'taxable':
                summary['taxable_accounts_only'] = False
                continue
            
            adjusted_gain_loss = gain_loss - wash_adjustment
            
            if is_long_term:
                if adjusted_gain_loss > 0:
                    summary['long_term_gains'] += adjusted_gain_loss
                else:
                    summary['long_term_losses'] += abs(adjusted_gain_loss)
            else:
                if adjusted_gain_loss > 0:
                    summary['short_term_gains'] += adjusted_gain_loss
                else:
                    summary['short_term_losses'] += abs(adjusted_gain_loss)
            
            summary['wash_sale_adjustments'] += wash_adjustment
            
            # Track largest gains/losses
            if adjusted_gain_loss > summary['largest_gain']:
                summary['largest_gain'] = adjusted_gain_loss
            if adjusted_gain_loss < summary['largest_loss']:
                summary['largest_loss'] = adjusted_gain_loss
        
        # Calculate net amounts
        summary['net_short_term'] = summary['short_term_gains'] - summary['short_term_losses']
        summary['net_long_term'] = summary['long_term_gains'] - summary['long_term_losses']
        summary['net_capital_gain_loss'] = summary['net_short_term'] + summary['net_long_term']
        summary['symbols_traded'] = list(summary['symbols_traded'])
        
        # Add tax implications
        summary.update(self._calculate_tax_implications(summary))
        
        return summary
    
    def _calculate_tax_implications(self, summary: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate estimated tax implications"""
        net_short_term = summary['net_short_term']
        net_long_term = summary['net_long_term']
        net_total = summary['net_capital_gain_loss']
        
        # Simplified tax rate assumptions (actual rates depend on income)
        ordinary_tax_rate = 0.24  # 24% bracket assumption
        long_term_cap_gains_rate = 0.15  # 15% LTCG rate assumption
        
        tax_implications = {
            'estimated_short_term_tax': max(0, net_short_term * ordinary_tax_rate),
            'estimated_long_term_tax': max(0, net_long_term * long_term_cap_gains_rate),
            'capital_loss_carryforward': max(0, -net_total - 3000) if net_total < -3000 else 0,
            'deductible_loss_current_year': min(3000, abs(net_total)) if net_total < 0 else 0,
            'tax_savings_from_losses': 0
        }
        
        if net_total < 0:
            # Tax savings from losses (can offset other gains and income up to $3k)
            deductible_amount = min(3000, abs(net_total))
            tax_implications['tax_savings_from_losses'] = deductible_amount * ordinary_tax_rate
        
        tax_implications['total_estimated_tax'] = (
            tax_implications['estimated_short_term_tax'] + 
            tax_implications['estimated_long_term_tax']
        )
        
        return tax_implications
    
    def analyze_unrealized_positions(self, current_prices: Dict[str, float]) -> List[Dict[str, Any]]:
        """Analyze unrealized gains/losses for tax planning"""
        cursor = self.conn.cursor()
        
        # Get current holdings
        cursor.execute('''
            SELECT symbol, SUM(shares) as total_shares, 
                   AVG(cost_basis_per_share) as avg_cost_basis,
                   account_type
            FROM tax_lots 
            WHERE shares > 0 AND is_closed = FALSE
            GROUP BY symbol, account_type
        ''')
        
        holdings = cursor.fetchall()
        unrealized_positions = []
        
        for symbol, shares, avg_cost_basis, account_type in holdings:
            if symbol not in current_prices:
                continue
            
            current_price = current_prices[symbol]
            current_value = shares * current_price
            total_cost_basis = shares * avg_cost_basis
            unrealized_gain_loss = current_value - total_cost_basis
            unrealized_gain_loss_pct = (unrealized_gain_loss / total_cost_basis) * 100
            
            # Get the purchase dates for holding period analysis
            cursor.execute('''
                SELECT purchase_date, shares, cost_basis_per_share
                FROM tax_lots 
                WHERE symbol = ? AND account_type = ? AND shares > 0 AND is_closed = FALSE
                ORDER BY purchase_date
            ''', (symbol, account_type))
            
            lots = cursor.fetchall()
            long_term_shares = 0
            short_term_shares = 0
            
            for purchase_date_str, lot_shares, _ in lots:
                purchase_date = datetime.strptime(purchase_date_str, '%Y-%m-%d').date()
                holding_days = (date.today() - purchase_date).days
                
                if holding_days > 365:
                    long_term_shares += lot_shares
                else:
                    short_term_shares += lot_shares
            
            position = {
                'symbol': symbol,
                'shares': shares,
                'avg_cost_basis': avg_cost_basis,
                'current_price': current_price,
                'current_value': current_value,
                'total_cost_basis': total_cost_basis,
                'unrealized_gain_loss': unrealized_gain_loss,
                'unrealized_gain_loss_pct': unrealized_gain_loss_pct,
                'long_term_shares': long_term_shares,
                'short_term_shares': short_term_shares,
                'account_type': account_type,
                'is_loss': unrealized_gain_loss < 0,
                'is_gain': unrealized_gain_loss > 0
            }
            
            unrealized_positions.append(position)
        
        return sorted(unrealized_positions, key=lambda x: x['unrealized_gain_loss'])
    
    def generate_tax_loss_harvesting_opportunities(self, current_prices: Dict[str, float],
                                                 min_loss_threshold: float = 500.0) -> List[Dict[str, Any]]:
        """Identify tax loss harvesting opportunities"""
        unrealized_positions = self.analyze_unrealized_positions(current_prices)
        
        opportunities = []
        current_date = date.today()
        
        for position in unrealized_positions:
            if not position['is_loss'] or position['account_type'] != 'taxable':
                continue
            
            unrealized_loss = abs(position['unrealized_gain_loss'])
            
            if unrealized_loss < min_loss_threshold:
                continue
            
            # Check for potential wash sale issues
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT MAX(transaction_date) as last_purchase
                FROM transactions 
                WHERE symbol = ? AND transaction_type = 'buy'
                AND account_type = 'taxable'
            ''', (position['symbol'],))
            
            result = cursor.fetchone()
            last_purchase_str = result[0] if result and result[0] else None
            
            wash_sale_concern = False
            if last_purchase_str:
                last_purchase = datetime.strptime(last_purchase_str, '%Y-%m-%d').date()
                days_since_purchase = (current_date - last_purchase).days
                wash_sale_concern = days_since_purchase < 30
            
            # Calculate potential tax benefit
            # Assume ordinary tax rate for short-term, LTCG rate for long-term
            ordinary_rate = 0.24
            ltcg_rate = 0.15
            
            if position['long_term_shares'] > 0:
                potential_tax_savings = unrealized_loss * ltcg_rate
            else:
                potential_tax_savings = unrealized_loss * ordinary_rate
            
            opportunity = {
                'symbol': position['symbol'],
                'unrealized_loss': unrealized_loss,
                'shares': position['shares'],
                'current_price': position['current_price'],
                'avg_cost_basis': position['avg_cost_basis'],
                'potential_tax_savings': potential_tax_savings,
                'wash_sale_concern': wash_sale_concern,
                'long_term_shares': position['long_term_shares'],
                'short_term_shares': position['short_term_shares'],
                'priority_score': unrealized_loss / 1000 + (potential_tax_savings / 100),
                'recommendation': self._generate_harvest_recommendation(position, wash_sale_concern)
            }
            
            opportunities.append(opportunity)
        
        return sorted(opportunities, key=lambda x: x['priority_score'], reverse=True)
    
    def _generate_harvest_recommendation(self, position: Dict[str, Any], 
                                       wash_sale_concern: bool) -> str:
        """Generate specific recommendation for tax loss harvesting"""
        if wash_sale_concern:
            return "WAIT - Recent purchase may trigger wash sale rule. Consider waiting 30+ days."
        
        unrealized_loss = abs(position['unrealized_gain_loss'])
        
        if unrealized_loss > 5000:
            return "HIGH PRIORITY - Sell to harvest significant tax loss"
        elif unrealized_loss > 1000:
            return "MODERATE PRIORITY - Consider selling for tax benefits"
        else:
            return "LOW PRIORITY - Small loss, evaluate if transaction costs are worth it"
    
    def generate_year_end_tax_strategy(self, current_prices: Dict[str, float]) -> Dict[str, Any]:
        """Generate comprehensive year-end tax planning strategy"""
        current_year = date.today().year
        tax_summary = self.calculate_tax_summary(current_year)
        unrealized_positions = self.analyze_unrealized_positions(current_prices)
        harvest_opportunities = self.generate_tax_loss_harvesting_opportunities(current_prices)
        
        # Calculate potential impact of harvesting all losses
        total_harvestable_losses = sum(opp['unrealized_loss'] for opp in harvest_opportunities 
                                     if not opp['wash_sale_concern'])
        total_potential_tax_savings = sum(opp['potential_tax_savings'] for opp in harvest_opportunities 
                                        if not opp['wash_sale_concern'])
        
        # Analyze current tax position
        current_net_gain_loss = tax_summary['net_capital_gain_loss']
        
        strategy = {
            'current_year': current_year,
            'current_tax_position': tax_summary,
            'total_harvestable_losses': total_harvestable_losses,
            'total_potential_tax_savings': total_potential_tax_savings,
            'harvest_opportunities_count': len(harvest_opportunities),
            'top_harvest_opportunities': harvest_opportunities[:5],
            'strategy_recommendations': [],
            'urgent_actions': [],
            'deadline_reminders': []
        }
        
        # Generate specific recommendations
        if current_net_gain_loss > 0 and total_harvestable_losses > 0:
            offset_amount = min(current_net_gain_loss, total_harvestable_losses)
            strategy['strategy_recommendations'].append({
                'action': 'HARVEST_LOSSES_TO_OFFSET_GAINS',
                'description': f"Harvest ${offset_amount:,.0f} in losses to offset current year gains",
                'potential_savings': offset_amount * 0.15,  # Assume LTCG rate
                'priority': 'HIGH'
            })
        
        if total_harvestable_losses > current_net_gain_loss + 3000:
            carryforward_amount = total_harvestable_losses - current_net_gain_loss - 3000
            strategy['strategy_recommendations'].append({
                'action': 'STRATEGIC_LOSS_TIMING',
                'description': f"Consider timing loss harvesting - ${carryforward_amount:,.0f} would carry forward",
                'potential_savings': 3000 * 0.24,  # Ordinary income deduction
                'priority': 'MEDIUM'
            })
        
        # Check for year-end deadlines
        days_until_year_end = (date(current_year, 12, 31) - date.today()).days
        if days_until_year_end <= 60:
            strategy['urgent_actions'].append({
                'action': 'YEAR_END_DEADLINE',
                'description': f"Only {days_until_year_end} days left for {current_year} tax moves",
                'deadline': f"{current_year}-12-31"
            })
        
        return strategy
    
    def get_portfolio_summary(self, current_prices: Dict[str, float]) -> Dict[str, Any]:
        """Get comprehensive portfolio summary for tax planning"""
        cursor = self.conn.cursor()
        
        # Get all transactions
        cursor.execute('SELECT COUNT(*) FROM transactions')
        total_transactions = cursor.fetchone()[0]
        
        # Get current year activity
        current_year = date.today().year
        cursor.execute('''
            SELECT COUNT(*) FROM transactions 
            WHERE strftime('%Y', transaction_date) = ?
        ''', (str(current_year),))
        current_year_transactions = cursor.fetchone()[0]
        
        # Get tax summary
        tax_summary = self.calculate_tax_summary(current_year)
        unrealized_positions = self.analyze_unrealized_positions(current_prices)
        
        # Calculate portfolio totals
        total_portfolio_value = sum(pos['current_value'] for pos in unrealized_positions)
        total_cost_basis = sum(pos['total_cost_basis'] for pos in unrealized_positions)
        total_unrealized_gain_loss = total_portfolio_value - total_cost_basis
        
        return {
            'portfolio_overview': {
                'total_portfolio_value': total_portfolio_value,
                'total_cost_basis': total_cost_basis,
                'total_unrealized_gain_loss': total_unrealized_gain_loss,
                'unrealized_gain_loss_pct': (total_unrealized_gain_loss / total_cost_basis * 100) if total_cost_basis > 0 else 0,
                'positions_count': len(unrealized_positions),
                'total_transactions': total_transactions,
                'current_year_transactions': current_year_transactions
            },
            'tax_summary': tax_summary,
            'unrealized_positions': unrealized_positions,
            'largest_unrealized_gain': max((pos['unrealized_gain_loss'] for pos in unrealized_positions if pos['is_gain']), default=0),
            'largest_unrealized_loss': min((pos['unrealized_gain_loss'] for pos in unrealized_positions if pos['is_loss']), default=0)
        }
    
    def close(self):
        """Close database connection"""
        self.conn.close()