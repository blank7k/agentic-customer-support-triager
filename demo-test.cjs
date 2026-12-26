// Check the standalone script against a minimal in-memory view. No browser required.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(__dirname + '/frontend/public/demo.html','utf8').split('<script>')[1].split('</script>')[0];
const element = () => ({children: [], append(...args){this.children.push(...args)},replaceChildren(){this.children=[]}});
const fields = {};
const get = id => fields[id] ??= element();
const document = {getElementById:get,createElement:element,querySelector:get,querySelectorAll:()=>[]};
const ctx = vm.createContext({document,location:{pathname:'/'}});
vm.runInContext(source,ctx);
const reply = () => get('thread').children.at(-1).children[1].textContent;
const ask = text => {get('msg').value=text;get('form').onsubmit({preventDefault(){}});return reply()};
assert.equal(get('samples').children.length,3);
assert.match(ask('Where is my package?'),/Which order/);
assert.match(ask('1042'),/Mumbai/);
assert.match(ask('What was I charged?'),/54/);
assert.match(ask('refund 1456'),/find/);
assert.match(ask('1044 charged twice'),/two settled/);
assert.match(ask('where is my refund for 1043?'),/another return/);
assert.ok(get('review').hidden);
for (const button of ['yes','no']){
 get('clear').onclick();
 get('samples').children[2].onclick();
 assert.equal(get('review').hidden,false);
 get(button).onclick();
 assert.match(reply(),button==='yes'?/approved/:/declined/);
 assert.equal(get('review').hidden,true);
}
assert.match(ask('contact me at person@example.org'),/leave out/i);
assert.match(ask('track 1042 and 1044'),/one order/);
console.log("Standalone scenarios passed");
get('clear').onclick();
assert.match(ask("Where the hell is my order?"),/sorry/);
assert.match(ask('1042'),/Mumbai/);
assert.match(ask("What if it doesn't arrive tomorrow?"),/shipping ticket for order 1042/);
assert.match(ask("It is past 8 pm and still not here"),/shipping ticket/);
assert.match(ask("How do I get a refund for 1043?"),/haven't started/);
assert.ok(get('review').hidden);
get('clear').onclick();
ask("I want a refund");
ask("1043");
assert.equal(get('review').hidden,false);
console.log("Delivery and consent passed");

get('clear').onclick();
assert.match(ask("I've been waiting five days and nobody has replied. Is my backpack still on the way?"),/sorry.*Which order/);
assert.match(ask('1042'),/Mumbai/);
assert.match(ask("What if it doesn't arrive tomorrow?"),/shipping ticket/);
console.log("Indirect shipping passed");
for (const id of ['1045','1046','1048']){
 get('clear').onclick();
 ask('Please refund '+id);
 assert.ok(get('review').hidden);
}
get('clear').onclick();
ask("Please refund 1047");
assert.equal(get('review').hidden,false);
get('yes').onclick();
assert.match(reply(),/\$129\.50.*1047/);
get('clear').onclick();
ask('Please refund 1050');
assert.equal(get('review').hidden,false);
get('no').onclick();
assert.match(reply(),/declined.*1050/);
console.log("Order boundaries and manager decisions passed");
