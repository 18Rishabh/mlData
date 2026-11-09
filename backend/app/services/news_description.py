"""Conditional transmission channels, distinct from publisher facts and sentiment."""

CHANNELS = {
    'Equity taxation': ('A tax increase can raise transaction costs; a cut can reduce them. Discussion alone does not change a tax rate.',
                        'Check the official notification, affected instruments and effective date. The market may already have anticipated the change.'),
    'Market regulation': ('Changes to margins, position limits or expiry rules can alter trading costs and participation. Effects differ across traders and brokers.',
                          'Check whether this is a draft, consultation or implemented rule, and which contracts it covers.'),
    'Rates / monetary policy': ('Rate and liquidity decisions can change borrowing costs and equity valuations. Bank margins also depend on deposit repricing and credit demand.',
                               'Compare the actual decision with expectations and read the policy guidance; a rate cut alone does not establish an index rally.'),
    'Economic data': ('Growth and inflation releases can change expectations for demand and interest rates. Stronger data can support earnings while also increasing rate concerns.',
                      'Compare the release with a reliable consensus and prior revisions. A beat or miss is unverified unless those figures are available.'),
    'Energy / shipping': ("Oil and shipping costs can affect India's import bill, inflation and company margins. Producers and fuel-consuming businesses can react differently.",
                          'Check whether this changes actual supply or only expectations. Lower oil can also reflect weaker demand.'),
    'Geopolitical disruption': ('Escalation or de-escalation can change global risk appetite, oil availability and shipping costs. The scale and duration matter.',
                                'Look for independent confirmation, affected routes and concrete sanctions or supply changes; early reports can be revised.'),
    'Trade / fiscal / market policy': ('Taxes, tariffs and trade restrictions can change business costs, demand and cross-border flows. Exporters and domestic producers may be affected differently.',
                                      'Check the final scope, exemptions and implementation date rather than assuming the headline applies to every company.'),
    'Rupee / currency policy': ('Currency moves and policy measures can affect import costs, foreign flows and exporters. Hedging and foreign-currency liabilities change company exposure.',
                               'Check the actual USD/INR move and official measure; a weaker rupee is not uniformly positive or negative for all sectors.'),
    'Global yields / dollar': ('US yields and the dollar can change global funding conditions, foreign-flow pressure and equity valuations.',
                              'Compare current yields, dollar and USD/INR together. This headline alone does not establish Indian index direction.'),
    'US technology': ('US technology earnings and policy changes may affect global risk appetite and demand expectations for Indian IT services.',
                      'Check the company guidance and client-spending implications. US technology stocks and Indian IT are not interchangeable exposures.'),
    'Supply-chain disruption': ('Supply interruptions can change freight rates, delivery times, input availability and business margins.',
                                'Check the route, product, duration and available alternatives before extending the impact to an Indian company or index.'),
    'Major company development': ('A company filing or reported development may affect its shares, sector and indices that include it. Index influence depends on constituent membership and weight.',
                                  'Read the original filing and financial figures. Publication alone does not establish an earnings surprise or a directional trade.'),
}


def describe_news(row, relevance):
    channel, watch = CHANNELS.get(relevance.get('category'), (
        'A reported development may affect market expectations; exposure and timing remain uncertain.',
        'Read the original source, check confirmation and compare the actual market reaction.'))
    return {'transmission': channel, 'watch_next': watch,
            'description_basis': 'Conditional explanation from headline category; not additional verified facts.'}
