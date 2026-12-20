"""Scanner tests on synthetic filing text. Run: python tests/test_scanner.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import scanner as S

K10 = b"""<html><head><title>x</title><style>p{}</style></head><body>
<ix:header><ix:hidden>new segment hidden</ix:hidden></ix:header>
<div><span>Item&#160;1.</span> <span>Business</span></div>
<p>Acme Industrial Inc. is a diversified manufacturer of motion control systems for factories and vehicles.</p>
<p>In 2024 we formed a new business unit, Acme Robotics, to sell autonomous material-handling systems to warehouse operators.</p>
<p>We hold more than 1,250 issued U.S. patents covering our core technologies.</p>
<p>Products introduced in the last five years represented 31% of net sales in 2025.</p>
<div>Item 1A. Risk Factors</div>
<p>Our new business unit may not achieve its goals, and new initiatives may expose us to new risks.</p>
<div>Item 7. Management&#8217;s Discussion and Analysis</div>
<p>During 2025 we invested $420 million to expand Acme Robotics capacity, including a new plant in Ohio.</p>
<p>Acme Robotics launched its second-generation platform and reached first commercial deliveries in the third quarter.</p>
<p>Our strategic priorities for 2026 are to scale Acme Robotics and to grow recurring software revenue.</p>
<p>Revenue was $5,000 million. We paid a dividend of $0.52 per share.</p>
<div>Item 8. Financial Statements</div>
<p>The new reportable segment is shown in Note 4.</p>
</body></html>"""

txt = S.html_to_text(K10)
assert 'hidden' not in txt
c = S.scan_text(txt, '10-K', want_description=True)
got = {(x['type'], x['item']) for x in c}
for x in c:
    print(x['type'], x['item'], x['value'], '|', x['sentence'][:90])
assert ('description', 'Item 1') in got, 'description from Item 1'
assert ('h2_named', 'Item 1') in got, 'a new business unit is named'
assert ('h2_resourced', 'Item 7') in got, 'money committed to growth'
assert any(x['type'] == 'h2_resourced' and x['value'] == 4.2e8 for x in c), 'amount read as 420 million'
assert ('h2_staged', 'Item 7') in got, 'launch and first deliveries'
assert ('h2_prioritized', 'Item 7') in got, 'stated priorities'
assert any(x['type'] == 'patent_count' and x['value'] == 1250 for x in c), 'patent count'
assert any(x['type'] == 'new_product_revenue_pct' and x['value'] == 31 for x in c), 'new-product share of sales'
assert not any(x['item'] == 'Item 1A' for x in c if x['type'].startswith('h2_')), 'risk factors are not read for the tests'
assert not any(x['item'] == 'Item 8' for x in c if x['type'].startswith('h2_')), 'financial statements are not read for the tests'
p = S.scan_text(txt, '10-K', prior=True)
assert {x['type'] for x in p} == {'h2_sustained'}, 'the prior report yields only h2_sustained candidates'
F20 = "Item 4. Information on the Company\nNovo Example A/S is a global healthcare company that develops treatments for chronic diseases.\n" \
      "We launched our new obesity platform in 12 markets and completed Phase 3 trials for two candidates.\n"
c2 = S.scan_text(F20, '20-F', want_description=True)
assert any(x['type'] == 'h2_staged' and x['item'] == 'Item 1' for x in c2), '20-F Item 4 maps to Item 1'
assert len(S.quote25(' '.join(['w'] * 40)).split()) == 25
print('Scanner tests: all passed.')
