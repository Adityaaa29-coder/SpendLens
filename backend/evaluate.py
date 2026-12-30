"""Run with python -m backend.evaluate. Fictional challenge set, not real-world validation."""
from .intelligence import predict

cases={
    'Food & dining':['Rose Bakery','Tandoor Corner','Midnight Noodles'],
    'Health':['Westside Diagnostics','Square Chemist','Dr Gupta'],
    'Education':['Axis Coaching','Bright Academy','Online Tutor'],
    'Utilities':['Home Broadband','West Gas Bill','Fiber Connection'],
    'Transport':['Night Taxi','North Toll Plaza','Rickshaw Stand'],
    'Entertainment':['Galaxy Theatre','Riverside Concert','Ticket Booth'],
    'Shopping':['Town Footwear','Summit Textiles','Sports Goods'],
    'Groceries':['Raj Kirana','Fresh Valley Vegetables','Spice Basket']
}
if __name__=='__main__':
    correct=assigned=total=0
    for category,examples in cases.items():
        for merchant in examples:
            guess,score=predict(merchant)
            print(f'{merchant:28} {category:18} {guess:18} {score:.2f}')
            total+=1
            assigned+=guess!='Uncategorised'
            correct+=category==guess
    print(f'Fictional examples: {total}. Assigned: {assigned}. Correct: {correct}. Deferred: {total-assigned}.')
