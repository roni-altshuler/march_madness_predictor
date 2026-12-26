"""Real keyboard, snapshot, filtering and request-ownership journeys."""
from playwright.sync_api import expect
from bracket_drilldown_browser import wait_pending


def assert_missing_issue(browser, base, static):
    page = browser.new_page(viewport=dict(width=390, height=844))
    endpoint = '**/data/centre/2027.json' if static else '**/api/centre?year=2027'

    def withhold_issue(route):
        response = route.fetch()
        data = response.json()
        # One missing estimate and one stale response containing an unissued number.
        for g in data['games']:
            if g['id'] in ('401909511', '401920574'):
                del g['issued_at']
                if g['id'] == '401909511':
                    g['p'] = None
                    del g['impact']
        route.fulfill(response=response, json=data)

    page.route(endpoint, withhold_issue)
    page.goto(base)
    page.get_by_role('link', name='Match centre', exact=True).click()
    page.select_option('#mc-status', 'scheduled')
    page.select_option('#mc-day', '2026-12-23')
    for game in ('401909511', '401920574'):
        button = page.locator(f'[data-match="{game}"]')
        expect(button.locator('b')).to_have_text(['—', '—'])
        button.focus()
        page.keyboard.press('Enter')
        card = page.locator('#mc-detail')
        expect(card).to_be_focused()
        expect(card).to_contain_text('No saved pre-tip estimate')
        expect(card.locator('.mc-odds b')).to_have_text(['—', '—'])
        expect(card.locator('.mc-explain, .mc-bar, time')).to_have_count(0)
        page.locator('#mc-back').click()
        expect(button).to_be_focused()
    page.locator('[data-tab="audit"]').click()
    expect(page.locator('.mc-audit')).to_contain_text('3110 saved scheduled estimates')
    page.close()


def assert_competition_navigation(browser, base, width):
    page = browser.new_page(viewport=dict(width=width, height=844), reduced_motion='reduce')
    errors: list[str] = []
    page.on('pageerror', lambda e: errors.append(str(e)))

    def visit(fragment):
        page.goto(base + '/#' + fragment)

    def enter(locator):
        locator.focus()
        page.keyboard.press('Enter')

    def unavailable(fragment, text):
        visit(fragment)
        expect(page.locator('main h1')).to_contain_text(text)
        expect(page.locator('[data-game], [data-match], .forecast-card, #record-accuracy')).to_have_count(0)
        assert page.url.endswith('#' + fragment), page.url
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')

    for year in ('2020', '2027', '1940', '02026', 'bogus', ''):
        for view in ('actual', 'sample'):
            unavailable(f'archive?year={year}&view={view}', 'Historical bracket unavailable')
    unavailable('evidence?year=2027', 'Season evidence unavailable')
    unavailable('record?season=2027', 'Track record unavailable')
    unavailable('home?year=2027', 'Home bracket unavailable')
    unavailable('record?year=2027', 'Ambiguous selection')
    unavailable('team?profile=espn%3A150&from=2027', 'Team history unavailable')
    unavailable('archive?year=2026&view=recommend&game=401858363', 'Game unavailable')
    unavailable('matchup?compare_year=2027', 'Matchup comparison unavailable')
    unavailable('archive?year=2026&game=401858363', 'Game unavailable')
    unavailable('centre?year=2026&year=2027&event=NIT', 'Ambiguous selection')
    visit('matchup?compare_year=2026&compare_game=401858363')
    expect(page.locator('#compare-status')).to_contain_text('Game unavailable')
    expect(page.locator('#compare-game')).to_have_value('')
    expect(page.locator('#compare-swap')).to_be_disabled()
    expect(page.locator('.forecast-card')).to_have_count(0)
    page.select_option('#compare-game', '2026-r6-0')
    expect(page.locator('#compare-status')).to_have_text('2026 saved matchup comparison loaded.')

    unavailable('archive?year=2026&event=NIT', 'Competition unavailable')
    enter(page.locator('main a.button'))
    event = page.locator('#mc-event')
    season = page.locator('#mc-year')
    first = page.locator('[data-match]').first
    expect(event).to_have_value('NIT')
    expect(page.locator('.mc-pagination')).to_contain_text('of 31')
    expect(first).to_have_attribute('data-match', '401858363')
    enter(first)
    detail = page.locator('#mc-detail')
    expect(detail).to_be_focused()
    expect(detail).to_contain_text('Auburn')
    expect(detail).to_contain_text('Tulsa')
    expect(detail.locator('.mc-record')).to_have_count(0)
    expect(detail.get_by_role('group', name='Last five, oldest first')).to_have_count(2)
    expect(detail.locator('a[href^="#record"], a[href^="#matchup"]')).to_have_count(0)
    enter(detail.get_by_role('link', name='View 2026 NIT records →'))
    expect(page.locator('.mc-table h2')).to_be_focused()
    expect(page.locator('.mc-table h2')).to_contain_text('2026 · NIT')
    expect(page.locator('.mc-table tbody tr')).to_have_count(32)
    assert sum(int(t) for t in page.locator('.mc-table tbody td:nth-child(2)').all_text_contents()) == 31
    page.go_back()
    expect(detail).to_be_focused()
    page.go_forward()
    expect(page.locator('.mc-table h2')).to_be_focused()
    enter(page.locator('[data-tab="audit"]'))
    expect(page.locator('.mc-audit')).to_contain_text('No separate NIT evaluation')
    expect(page.locator('.mc-audit')).not_to_contain_text('269 / 377')
    expect(page.locator('.mc-audit > a')).to_have_css('text-decoration-line', 'underline')

    season.focus()
    page.keyboard.press('ArrowDown')
    expect(first).to_have_attribute('data-match', '401751980')
    expect(event).to_have_value('NIT')
    expect(season).to_be_focused()
    page.keyboard.press('Home')
    expect(page.locator('.mc-empty')).to_contain_text('2027 · NIT')
    expect(page.locator('[data-match], #mc-day, #mc-team, #mc-status')).to_have_count(0)
    page.reload()
    expect(event).to_have_value('NIT')
    expect(page.locator('.mc-empty')).to_contain_text('No games')
    enter(page.locator('#mc-recover'))
    expect(event).to_have_value('')
    expect(event).to_be_focused()
    page.go_back()
    expect(page.locator('.mc-empty')).to_contain_text('2027 · NIT')
    page.go_back()
    expect(first).to_have_attribute('data-match', '401751980')
    page.go_forward()
    expect(page.locator('.mc-empty')).to_contain_text('2027 · NIT')
    page.select_option('#mc-year', '2026')
    expect(first).to_have_attribute('data-match', '401858363')
    page.select_option('#mc-event', 'NCAA tournament')
    expect(page.locator('.mc-pagination')).to_contain_text('of 67')
    page.go_back()
    expect(first).to_have_attribute('data-match', '401858363')
    page.go_forward()
    expect(first).to_have_attribute('data-match', '401856600')

    for competition, game in [('NIT', '401751980'), ('NIT', '401856600'),
                              ('NCAA+tournament', '401858363')]:
        fragment = f'centre?year=2026&event={competition}&game={game}&inspect=1'
        visit(fragment)
        expect(page.locator('.mc-empty')).to_contain_text('Game unavailable')
        expect(page.locator('[data-match], #mc-detail')).to_have_count(0)
        assert page.url.endswith(fragment)
    visit('centre?year=2027&event=NCAA+tournament')
    expect(page.locator('.mc-empty')).to_contain_text('field is unknown')
    expect(page.locator('[data-match]')).to_have_count(0)
    enter(page.locator('.mc-snapshot a'))
    expect(page.locator('main')).to_contain_text('FIELD NOT ANNOUNCED')
    visit('archive?year=2025')
    expect(page.locator('[data-game]').first).to_be_visible()
    page.select_option('#archive-year', '2026')
    expect(page.locator('[data-game]').first).to_have_attribute('data-game', '2026-r1-0')
    page.go_back()
    expect(page.locator('#archive-year')).to_have_value('2025')
    page.go_forward()
    expect(page.locator('#archive-year')).to_have_value('2026')
    assert not errors, errors
    page.close()


def assert_archive_forward_race(browser, base, static):
    """Resolve real 2025 data after Forward updates the URL but before hashchange."""
    page = browser.new_page(viewport=dict(width=390, height=844), reduced_motion='reduce')
    page.goto(base)
    expect(page.locator('.home-context')).to_be_visible()
    page.evaluate("""() => {
        const fetchOriginal = window.fetch;
        window.heldSeasons = [];
        window.fetch = async (...args) => {
            const response = await fetchOriginal(...args);
            if (response.url.endsWith('/api/season?year=2025') || response.url.endsWith('/seasons/2025.json')) {
                const read = response.json.bind(response);
                response.json = async () => {
                    const data = await read();
                    return new Promise(resolve => heldSeasons.push(() => resolve(data)));
                };
            }
            return response;
        };
        addEventListener('popstate', () => {
            if (location.hash.startsWith('#archive?year=2026')) {
                window.fetch = fetchOriginal;
                for (const release of heldSeasons.splice(0)) release();
            }
        });
    }""")
    page.goto(base + '/#archive?year=2025')
    page.wait_for_function('heldSeasons.length === 1')
    page.select_option('#archive-year', '2026')
    first = page.locator('[data-game]').first
    expect(first).to_have_attribute('data-game', '2026-r1-0')
    target = page.url
    page.go_back()
    expect(page.locator('#archive-year')).to_have_value('2025')
    if not static:  # The static reader reuses the first pending request.
        page.wait_for_function('heldSeasons.length === 2')
    page.go_forward()
    page.wait_for_function('heldSeasons.length === 0')
    expect(first).to_have_attribute('data-game', '2026-r1-0')
    expect(page.locator('#archive-year')).to_have_value('2026')
    expect(page).to_have_url(target)
    page.close()


def assert_match_centre(browser, shots, base, static):
    mode = 'static' if static else 'api'
    assert_missing_issue(browser, base, static)
    assert_archive_forward_race(browser, base, static)
    endpoint = '**/data/centre/2026.json' if static else '**/api/centre?year=2026'
    for width in [390, 1440]:
        assert_competition_navigation(browser, base, width)
        page = browser.new_page(viewport=dict(width=width, height=844 if width == 390 else 1000),
                                reduced_motion='reduce')
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto(base + '/#centre?year=2027&status=scheduled')
        expect(page.locator('#mc-status')).to_have_value('scheduled', timeout=15000)
        expect(page.locator('.mc-pagination')).to_contain_text('3112')
        expect(page.locator('[data-match]')).to_have_count(20)
        page.select_option('#mc-event', 'Southwest Maui Invitational')
        expect(page.locator('#mc-status')).to_have_value('all')
        expect(page.locator('.mc-time').first).to_contain_text('Final')
        page.select_option('#mc-event', 'Big East Conference')
        page.select_option('#mc-status', 'scheduled')
        page.fill('#mc-team', 'Creighton')
        page.select_option('#mc-day', '2026-12-23')
        button = page.locator('[data-match="401920574"]')
        button.focus()
        page.keyboard.press('Enter')
        card = page.locator('#mc-detail')
        expect(card).to_be_focused()
        expect(card).to_contain_text('69.0%')
        expect(card).to_contain_text('Publication unverified')
        expect(card).to_contain_text('2026-12-22')
        expect(card.locator('.mc-odds')).to_have_count(1)
        expect(card.locator('.mc-link')).to_have_count(1)
        page.reload()
        expect(page.locator('#mc-day')).to_have_value('2026-12-23', timeout=15000)
        expect(card).to_contain_text('Creighton')
        page.locator('#mc-back').click()
        expect(button).to_be_focused()
        page.fill('#mc-team', '<img onerror=alert(1)>')
        expect(page.locator('#mc-reset')).to_be_visible()
        expect(page.locator('main img')).to_have_count(0)
        page.locator('#mc-reset').click()
        page.select_option('#mc-year', '2026')
        expect(page.locator('#mc-event')).to_have_value('NCAA tournament', timeout=15000)
        expect(page.locator('.mc-pagination')).to_contain_text('of 67')
        expect(page.locator('nav a[href="#centre"]')).to_have_attribute('aria-current', 'page')
        first = page.locator('[data-match]').first
        page.evaluate('scrollTo(0,0)')
        assert first.bounding_box()['y'] + first.bounding_box()['height'] < page.viewport_size['height']
        page.screenshot(path=shots/f'centre-{mode}-list-{width}.png')
        first.focus()
        page.keyboard.press('Enter')
        expect(card).to_contain_text('Michigan')
        expect(card).to_contain_text('69 – 63')
        record = card.get_by_role('region', name='Postgame record')
        expect(record).to_contain_text('Lucas Oil Stadium')
        expect(record.locator('time')).to_have_attribute('datetime', '2026-04-06')
        expect(record.get_by_role('link', name='Official box score')).to_have_attribute(
            'href', 'https://uconnhuskies.com/sports/mens-basketball/stats/2025-26/michigan/boxscore/25486')
        coverage = page.locator('.mc-source')
        expect(coverage).to_contain_text('Venue coverage · 3 of 67 NCAA tournament games')
        expect(coverage.get_by_text('Wikidata · CC0 1.0')).to_have_attribute(
            'href', 'https://www.wikidata.org/w/index.php?title=Q867160&oldid=2544776230')
        expect(record).to_contain_text('Starting lineups and coaches unavailable')
        expect(record.get_by_role('link')).to_have_count(1)
        expect(record.locator('details')).to_have_count(0)
        expect(card).to_contain_text('53.9%')
        expect(card).to_contain_text('68.3%')
        expect(card).to_contain_text('2026-03-16')
        expect(card.locator('.mc-odds')).to_have_count(2)
        page.locator('.mc-explain summary').focus()
        page.keyboard.press('Enter')
        expect(page.locator('.mc-effect')).to_have_count(6)
        expect(page.locator('.mc-effect').first).to_contain_text('Net efficiency')
        page.keyboard.press('Enter')
        page.select_option('#theme-choice', 'dark')
        if width == 390:
            card.evaluate("e=>e.scrollIntoView({block:'start'})")
        else:
            page.evaluate('scrollTo(0,0)')
        page.screenshot(path=shots/f'centre-{mode}-detail-{width}.png')
        card.get_by_role('link', name='Compare tournament models →').click()
        expect(page.locator('#compare-game')).to_have_value('2026-r6-0', timeout=15000)
        page.go_back()
        expect(card).to_contain_text('Michigan', timeout=15000)
        page.locator('#mc-back').click()
        expect(first).to_be_focused()
        for _ in range(3):
            page.locator('#mc-next').click()
        expect(page.locator('[data-match]')).to_have_count(7)
        page.locator('[data-match]').last.click()
        expect(card).to_contain_text('First Four')
        expect(card.locator('.mc-odds')).to_have_count(1)
        page.locator('#mc-back').click()
        page.select_option('#mc-event', 'NIT')
        expect(page.locator('.mc-pagination')).to_contain_text('of 31')
        page.select_option('#mc-event', 'Big Ten Conference')
        page.locator('[data-tab="table"]').click()
        expect(page.locator('.mc-table')).to_contain_text('Michigan')
        assert sum(int(t) for t in page.locator('tbody td:nth-child(2)').all_text_contents()) == 180
        page.locator('[data-tab="audit"]').click()
        for text in ['269 / 377', '255 / 377', '239 / 377', '43 / 63', '0.19931']:
            expect(page.locator('.mc-audit')).to_contain_text(text)
        for check in (320, 390, 720, 721, 768, 1001, 1440):
            page.set_viewport_size(dict(width=check, height=844))
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.select_option('#mc-year', '2019')
        expect(page.locator('#mc-detail')).to_contain_text('First training season', timeout=15000)
        expect(page.locator('#mc-detail')).to_contain_text('—')
        page.goto(base + '/#centre?year=2026&status=scheduled&game=401856479&inspect=1')
        expect(page.locator('[data-match][aria-pressed="true"]')).to_have_attribute('data-match', '401856479')
        expect(page.locator('#mc-status')).to_have_value('final')
        page.goto(base + '/#centre?year=2027&status=upcoming&game=401909511&inspect=1')
        expect(page.locator('[data-match][aria-pressed="true"]')).to_have_attribute('data-match', '401909511')
        page.goto(base + '/#centre?year=2020')
        expect(page.locator('#mc-season')).to_contain_text('cancelled')
        page.goto(base + '/#centre?year=1940')
        expect(page.locator('#mc-season')).to_contain_text('No competition schedule')
        assert not errors, errors
        page.close()

    page = browser.new_page()
    pending = []
    page.route(endpoint, lambda route: pending.append(route))
    page.goto(base + '/#centre?year=2026')
    wait_pending(page, pending, 1)
    page.select_option('#mc-year', '2027')
    expect(page.locator('#mc-team')).to_be_visible(timeout=15000)
    pending[0].fulfill(status=503, json={'error': 'test failure'})
    expect(page.locator('#mc-year')).to_have_value('2027')
    page.select_option('#mc-year', '2026')
    wait_pending(page, pending, 2)
    pending[-1].fulfill(status=503, json={'error': 'test failure'})
    expect(page.locator('#mc-retry')).to_be_visible()
    page.unroute(endpoint)
    page.locator('#mc-retry').focus()
    page.keyboard.press('Enter')
    expect(page.locator('#mc-year')).to_be_focused(timeout=15000)
    expect(page.locator('#mc-event')).to_have_value('NCAA tournament')
    page.close()
    print(f'Match centre {mode} journeys passed')
