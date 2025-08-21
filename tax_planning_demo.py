from capital_gains_analyzer import CapitalGainsAnalyzer, TransactionType, AccountType
from datetime import datetime, date, timedelta
import random
import numpy as np

def generate_sample_portfolio():
    """Generate sample portfolio with realistic transactions"""
    analyzer = CapitalGainsAnalyzer()
    
    # Sample stocks with varying scenarios
    stocks = [
        {'symbol': 'AAPL', 'base_price': 150},
        {'symbol': 'MSFT', 'base_price': 300},
        {'symbol': 'GOOGL', 'base_price': 2500},
        {'symbol': 'TSLA', 'base_price': 200},
        {'symbol': 'NVDA', 'base_price': 400},
        {'symbol': 'SPY', 'base_price': 400},
        {'symbol': 'QQQ', 'base_price': 350},
        {'symbol': 'VTI', 'base_price': 200}
    ]
    
    # Generate transactions over 2 years for realistic scenarios
    start_date = date.today() - timedelta(days=730)  # 2 years ago
    
    transaction_count = 0
    
    for stock in stocks:
        symbol = stock['symbol']
        base_price = stock['base_price']
        
        # Generate multiple buy transactions over time
        num_purchases = random.randint(2, 5)
        
        for i in range(num_purchases):
            # Random date in the past 2 years
            days_back = random.randint(30, 730)
            purchase_date = (date.today() - timedelta(days=days_back)).strftime('%Y-%m-%d')
            
            # Price with some volatility
            price_variation = random.uniform(0.8, 1.3)
            purchase_price = base_price * price_variation
            
            # Random number of shares
            shares = random.randint(10, 100)
            
            # Add some transaction fees
            fees = random.uniform(0, 9.99)
            
            # Most transactions in taxable accounts, some in retirement accounts
            account_type = AccountType.TAXABLE if random.random() > 0.2 else random.choice([AccountType.TRADITIONAL_IRA, AccountType.ROTH_IRA])
            
            analyzer.add_transaction(
                symbol=symbol,
                transaction_type=TransactionType.BUY,
                shares=shares,
                price_per_share=purchase_price,
                transaction_date=purchase_date,
                fees=fees,
                account_type=account_type,
                notes=f"Purchase {i+1} for {symbol}"
            )
            
            transaction_count += 1
        
        # Generate some sales for realized gains/losses
        if random.random() > 0.3:  # 70% chance of having sales
            num_sales = random.randint(1, 2)
            
            for i in range(num_sales):
                # Sale date (more recent than purchases)
                days_back = random.randint(10, 365)
                sale_date = (date.today() - timedelta(days=days_back)).strftime('%Y-%m-%d')
                
                # Sale price with volatility
                price_variation = random.uniform(0.7, 1.4)
                sale_price = base_price * price_variation
                
                # Sell fewer shares than owned
                shares_to_sell = random.randint(5, 30)
                
                # Add some transaction fees
                fees = random.uniform(0, 9.99)
                
                try:
                    analyzer.add_transaction(
                        symbol=symbol,
                        transaction_type=TransactionType.SELL,
                        shares=shares_to_sell,
                        price_per_share=sale_price,
                        transaction_date=sale_date,
                        fees=fees,
                        account_type=AccountType.TAXABLE,
                        notes=f"Sale {i+1} for {symbol}"
                    )
                    transaction_count += 1
                except ValueError:
                    # Not enough shares to sell, skip this transaction
                    pass
    
    # Add some dividend transactions
    dividend_stocks = ['AAPL', 'MSFT', 'SPY', 'VTI']
    for symbol in dividend_stocks:
        # Quarterly dividends for the past year
        for quarter in range(4):
            dividend_date = (date.today() - timedelta(days=90 * quarter + 30)).strftime('%Y-%m-%d')
            dividend_per_share = random.uniform(0.5, 2.0)
            
            # Estimate shares owned (simplified)
            estimated_shares = random.randint(20, 100)
            
            analyzer.add_transaction(
                symbol=symbol,
                transaction_type=TransactionType.DIVIDEND,
                shares=estimated_shares,
                price_per_share=dividend_per_share,
                transaction_date=dividend_date,
                account_type=AccountType.TAXABLE,
                notes=f"Quarterly dividend for {symbol}"
            )
            transaction_count += 1
    
    print(f"Generated {transaction_count} sample transactions")
    return analyzer

def demonstrate_tax_analysis():
    """Demonstrate comprehensive tax analysis capabilities"""
    print("="*80)
    print("CAPITAL GAINS/LOSS ANALYZER FOR TAX PLANNING")
    print("="*80)
    
    # Generate sample portfolio
    print("\nGenerating sample portfolio with realistic transactions...")
    analyzer = generate_sample_portfolio()
    
    # Current market prices (simulate current values)
    current_prices = {
        'AAPL': 175.50,
        'MSFT': 380.25,
        'GOOGL': 2750.80,
        'TSLA': 185.30,
        'NVDA': 485.60,
        'SPY': 445.20,
        'QQQ': 375.85,
        'VTI': 215.40
    }
    
    # Tax summary for current year
    print(f"\n1. TAX SUMMARY FOR {date.today().year}")
    print("-" * 50)
    
    tax_summary = analyzer.calculate_tax_summary(date.today().year)
    
    print(f"Transactions this year: {tax_summary['transactions_count']}")
    print(f"Symbols traded: {', '.join(tax_summary['symbols_traded'][:5])}")
    if len(tax_summary['symbols_traded']) > 5:
        print(f"  ... and {len(tax_summary['symbols_traded']) - 5} more")
    
    print(f"\nShort-term gains: ${tax_summary['short_term_gains']:,.2f}")
    print(f"Short-term losses: ${tax_summary['short_term_losses']:,.2f}")
    print(f"Net short-term: ${tax_summary['net_short_term']:,.2f}")
    
    print(f"\nLong-term gains: ${tax_summary['long_term_gains']:,.2f}")
    print(f"Long-term losses: ${tax_summary['long_term_losses']:,.2f}")
    print(f"Net long-term: ${tax_summary['net_long_term']:,.2f}")
    
    print(f"\nNET CAPITAL GAIN/LOSS: ${tax_summary['net_capital_gain_loss']:,.2f}")
    print(f"Wash sale adjustments: ${tax_summary['wash_sale_adjustments']:,.2f}")
    
    print(f"\nEstimated tax liability: ${tax_summary['total_estimated_tax']:,.2f}")
    if tax_summary['deductible_loss_current_year'] > 0:
        print(f"Deductible loss (current year): ${tax_summary['deductible_loss_current_year']:,.2f}")
    if tax_summary['capital_loss_carryforward'] > 0:
        print(f"Loss carryforward to next year: ${tax_summary['capital_loss_carryforward']:,.2f}")
    
    # Portfolio overview
    print(f"\n2. PORTFOLIO OVERVIEW")
    print("-" * 50)
    
    portfolio_summary = analyzer.get_portfolio_summary(current_prices)
    overview = portfolio_summary['portfolio_overview']
    
    print(f"Total portfolio value: ${overview['total_portfolio_value']:,.2f}")
    print(f"Total cost basis: ${overview['total_cost_basis']:,.2f}")
    print(f"Unrealized gain/loss: ${overview['total_unrealized_gain_loss']:,.2f} ({overview['unrealized_gain_loss_pct']:.1f}%)")
    print(f"Current positions: {overview['positions_count']}")
    print(f"Total transactions: {overview['total_transactions']}")
    
    # Unrealized positions analysis
    print(f"\n3. UNREALIZED POSITIONS ANALYSIS")
    print("-" * 50)
    
    unrealized_positions = analyzer.analyze_unrealized_positions(current_prices)
    
    if unrealized_positions:
        print(f"{'Symbol':<8} {'Shares':<8} {'Cost Basis':<12} {'Current Val':<12} {'Gain/Loss':<12} {'% Change':<10} {'Term':<8}")
        print("-" * 75)
        
        for pos in unrealized_positions[:10]:  # Show top 10
            term_status = "Mixed" if pos['long_term_shares'] > 0 and pos['short_term_shares'] > 0 else "LT" if pos['long_term_shares'] > 0 else "ST"
            print(f"{pos['symbol']:<8} {pos['shares']:<8.0f} ${pos['total_cost_basis']:<11,.0f} "
                  f"${pos['current_value']:<11,.0f} ${pos['unrealized_gain_loss']:<11,.0f} "
                  f"{pos['unrealized_gain_loss_pct']:<9.1f}% {term_status:<8}")
    
    # Tax loss harvesting opportunities
    print(f"\n4. TAX LOSS HARVESTING OPPORTUNITIES")
    print("-" * 50)
    
    harvest_opportunities = analyzer.generate_tax_loss_harvesting_opportunities(current_prices, min_loss_threshold=100)
    
    if harvest_opportunities:
        print(f"Found {len(harvest_opportunities)} loss harvesting opportunities:")
        print(f"\n{'Symbol':<8} {'Loss Amount':<12} {'Tax Savings':<12} {'Priority':<10} {'Recommendation':<30}")
        print("-" * 80)
        
        for opp in harvest_opportunities[:5]:  # Show top 5
            priority = "HIGH" if opp['priority_score'] > 5 else "MED" if opp['priority_score'] > 2 else "LOW"
            recommendation = opp['recommendation'][:29] + "..." if len(opp['recommendation']) > 30 else opp['recommendation']
            
            print(f"{opp['symbol']:<8} ${opp['unrealized_loss']:<11,.0f} "
                  f"${opp['potential_tax_savings']:<11,.0f} {priority:<10} {recommendation:<30}")
        
        total_loss = sum(opp['unrealized_loss'] for opp in harvest_opportunities if not opp['wash_sale_concern'])
        total_savings = sum(opp['potential_tax_savings'] for opp in harvest_opportunities if not opp['wash_sale_concern'])
        
        print(f"\nTotal harvestable losses: ${total_loss:,.2f}")
        print(f"Total potential tax savings: ${total_savings:,.2f}")
    else:
        print("No significant loss harvesting opportunities found.")
    
    # Year-end tax strategy
    print(f"\n5. YEAR-END TAX STRATEGY")
    print("-" * 50)
    
    strategy = analyzer.generate_year_end_tax_strategy(current_prices)
    
    print(f"Current tax position: ${strategy['current_tax_position']['net_capital_gain_loss']:,.2f}")
    print(f"Harvestable losses available: ${strategy['total_harvestable_losses']:,.2f}")
    print(f"Potential tax savings: ${strategy['total_potential_tax_savings']:,.2f}")
    
    if strategy['strategy_recommendations']:
        print(f"\nRECOMMENDATIONS:")
        for i, rec in enumerate(strategy['strategy_recommendations'], 1):
            print(f"{i}. {rec['action']}: {rec['description']}")
            print(f"   Priority: {rec['priority']}, Potential savings: ${rec['potential_savings']:,.2f}")
    
    if strategy['urgent_actions']:
        print(f"\nURGENT ACTIONS:")
        for action in strategy['urgent_actions']:
            print(f"WARNING: {action['description']}")
    
    # Wash sale analysis
    print(f"\n6. WASH SALE ANALYSIS")
    print("-" * 50)
    
    cursor = analyzer.conn.cursor()
    cursor.execute('''
        SELECT symbol, sale_date, loss_amount, disallowed_loss
        FROM wash_sales 
        WHERE strftime('%Y', sale_date) = ?
        ORDER BY sale_date DESC
    ''', (str(date.today().year),))
    
    wash_sales = cursor.fetchall()
    
    if wash_sales:
        print(f"Wash sales detected this year: {len(wash_sales)}")
        print(f"\n{'Symbol':<8} {'Sale Date':<12} {'Loss Amount':<12} {'Disallowed':<12}")
        print("-" * 50)
        
        total_disallowed = 0
        for symbol, sale_date, loss_amount, disallowed_loss in wash_sales:
            print(f"{symbol:<8} {sale_date:<12} ${loss_amount:<11,.0f} ${disallowed_loss:<11,.0f}")
            total_disallowed += disallowed_loss
        
        print(f"\nTotal disallowed losses: ${total_disallowed:,.2f}")
    else:
        print("No wash sales detected this year.")
    
    # Tax planning insights
    print(f"\n7. TAX PLANNING INSIGHTS")
    print("-" * 50)
    
    net_gain_loss = tax_summary['net_capital_gain_loss']
    
    if net_gain_loss > 0:
        print(f"GOOD: You have net capital gains of ${net_gain_loss:,.2f}")
        print("  Consider harvesting losses to offset gains and reduce tax liability")
    elif net_gain_loss < 0:
        print(f"GOOD: You have net capital losses of ${abs(net_gain_loss):,.2f}")
        print("  You can deduct up to $3,000 against ordinary income")
        if abs(net_gain_loss) > 3000:
            carryforward = abs(net_gain_loss) - 3000
            print(f"  Remaining ${carryforward:,.2f} can be carried forward to future years")
    else:
        print("GOOD: You have neutral capital gains/losses for tax purposes")
    
    # Check for opportunities
    unrealized_gains = [pos for pos in unrealized_positions if pos['is_gain']]
    unrealized_losses = [pos for pos in unrealized_positions if pos['is_loss']]
    
    if unrealized_gains and net_gain_loss < 0:
        print(f"\nOPPORTUNITY: You have unrealized gains and realized losses")
        print("   Consider taking some gains to utilize your capital loss carryforward")
    
    if unrealized_losses and net_gain_loss > 0:
        print(f"\nOPPORTUNITY: You have unrealized losses and realized gains")
        print("   Consider harvesting losses before year-end to offset gains")
    
    # Days until year-end
    days_until_year_end = (date(date.today().year, 12, 31) - date.today()).days
    if days_until_year_end <= 90:
        print(f"\nREMINDER: Only {days_until_year_end} days left for {date.today().year} tax planning moves")
    
    analyzer.close()
    
    print(f"\nCapital gains/loss analysis completed!")

if __name__ == "__main__":
    demonstrate_tax_analysis()