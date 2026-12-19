# Ek request ka safar

[Architecture](../../ARCHITECTURE.md) | [Next](trust.md)

Maya ne ek book mangayi hai. Woh phone par **Track order** dabati hai. Uska sawaal hai, “Kya meri book bhej di gayi hai?”

App jo sawaal server ko bhejti hai, use **request** kehte hain. Server se jo jawab aata hai, use **response** kehte hain.

![Maya ke order par do baar permission check hoti hai. Agar kisi bhi baar permission na mile, toh order ki details nahi bheji jaati.](../order-flow.svg)

## Do baar check kyun?

1. **Padhne se pehle.** North aur South do alag companies hain. Dono ke paas order number 42 hai. Maya ka account North mein hai. Server check karta hai ki North ka order 42 Maya ka hi hai.
2. **Jawab bhejne se pehle.** Maan lo, beech mein us program ki permission hat gayi jo order check kar raha tha. Ab jawab taiyaar hone par bhi server use rok deta hai. Maya ko error dikh sakta hai, lekin order ki details nahi milti.

Agar dono checks pass ho jaayein, Maya ko **SHIPPED** dikhega. Iska matlab hai ki book bhej di gayi hai. Uska ghar ka address dikhane ki zaroorat hi nahi thi.

## Khud guess karo

Jay ko Maya ka order number pata hai. Kya woh apne account se Maya ka order dekh sakta hai?

<details>
<summary>Jawab dekho</summary>

**Nahi.** Number sirf order dhoondhne mein madad karta hai. Server ye bhi dekhta hai ki order kis company aur kis customer ka hai.

</details>

## Iski limit kya hai?

Jo jawab pehle hi bheja ja chuka hai, use system wapas nahi le sakta. Isliye doosra check jawab bhejne se pehle hota hai. Abhi yeh demo tumhare computer par banaavti orders ke saath chalta hai.

[English walkthrough](../../README.md) · [Phone server se kaise judta hai?](connection.md)

<details>
<summary>For developers · goals and limits of the proposed design</summary>

## What we are building

**Product.** The goal is an open-source set of controls for applications that receive requests, call services, change state and release data. Developers declare the operations their service offers. The platform enforces the contract at the network, service, data and output boundaries. A deployment can begin with one API in an existing environment.

**First reference flow.** A multi-tenant order service with two customers in different organizations who both have order 42. Start with one status read. Add a cancellation to cover writes, retries, approvals and events. The example is a way to test reusable controls. There is no dependency on e-commerce or AI.

**Scope of the earlier work.** The existing chakra.py demo assumes identity, stores fake orders in one process and selects approved text. It illustrates one narrow decision. Its timing cannot predict network or production performance. No choice of language, cloud, gateway or database is locked in by that demo.

## What success means

1. A valid connection gives no authority to perform a business operation. Every operation has its own identity, scope, cost and expiry.
2. A layer mistakenly allowing a request must leave a second, independently enforced limit on the specific harm we claim to prevent. Document any exception and its blast radius.
3. An allowed read cannot silently become a write, a bulk export, a call to an arbitrary server or an operation for another tenant.
4. A denied operation produces no protected response bytes or unauthorized side effects. Security audit events and minimal protocol errors are allowed.
5. The design keeps working during overload, control service outages, credential rotation, rolling updates and recovery within stated limits. Failures must have bounded cost.
6. Developers should be able to adopt one endpoint, see the decision trail, test it locally and roll it back without replacing their application.

## What “enter but cannot exit” means

The thing to contain is **unauthorized data and authority**. A connection is a resource. Holding it open indefinitely gives an attacker a cheap way to exhaust capacity. Stop work, cancel queued tasks where possible, discard the protected result, return a small protocol-appropriate error or reset the affected stream and release resources. Keep sanitized evidence.

An attacker can still observe timing, error categories, allowed public data and anything already sent. A client can copy information it was legitimately given. A committed payment cannot be undone by withholding its HTTP response. These limits shape where each control belongs.

</details>
