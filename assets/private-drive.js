export function privateOptions(room, option, garage, button, icon, start, code) {
  const create = room.replace ? 'replace' : 'create'
  const invitation = room.replace ? 'Replace open drive' : 'Create Invitation'
  const road = room.road || (room.highway ? 'expressway' : 'valley')
  const route = road === 'expressway' ? 'Bay Expressway' : road === 'aurora' ? 'Aurora Pass' : road === 'furka' ? 'Furka Pass' : road === 'sakura' ? 'Sakura Pass' : 'Autumn Valley'
  const theme = road === 'expressway' ? 'bay' : road === 'aurora' || road === 'furka' ? road : road === 'sakura' ? 'sakura' : 'valley'
  return `
    <div class="privateSetup ${theme}">
      ${button(create, invitation + '<small>Invite your friends to join</small>', 'duo')}
      ${option('duo-road','Route',route,'pin')}
      ${option('duo-sector','Start',start,'pin')}
      ${option('duo-size','Room size',room.size+' players','duo')}
      ${garage}
      <button class="row" data-action="duo-remember" role="switch" aria-checked="${room.saved}">
        ${icon('duoCopy')}<span>Remember this device</span><i></i>
      </button>
      <div class="joinLine">
        ${button('join','Join with code','duoKey')}
        <input id="driveCode" aria-label="Invitation code" value="${code}" placeholder="Enter code…" autocomplete="off" spellcheck="false" maxlength="160" enterkeyhint="go">
      </div>
      <button class="row launch" data-action="duo-${room.replace ? 'replace' : 'launch'}">
        <span>${room.replace ? 'Replace open drive' : 'Start Private Drive'}</span>
      </button>
      ${button('forget',room.confirmForget ? 'Forget now' : 'Forget host pass','close')}
    </div>`
}
