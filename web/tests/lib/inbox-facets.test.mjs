import { test } from "node:test";
import assert from "node:assert/strict";
import { experienceBand, minYears, regionsFromLocation, siteFromUrl } from "../../src/lib/inbox-facets.mjs";
import { parseInbox } from "../../src/lib/pipeline-table.mjs";

test("a posting URL names its job site, and an employer's own site names none", () => {
  assert.equal(siteFromUrl("https://www.naukri.com/job-listings-java-developer-123"), "naukri");
  assert.equal(siteFromUrl("https://in.indeed.com/viewjob?jk=1"), "indeed");
  assert.equal(siteFromUrl("https://www.linkedin.com/jobs/view/4485940012"), "linkedin");
  assert.equal(siteFromUrl("https://www.instahyre.com/job-1-sde-at-acme-gurgaon/"), "instahyre");
  assert.equal(siteFromUrl("https://weworkremotely.com/remote-jobs/acme-backend"), "remote-board");
  assert.equal(siteFromUrl("https://acme.wd1.myworkdayjobs.com/en-US/careers/job/1"), "workday");
  assert.equal(siteFromUrl("https://careers.unitedhealthgroup.com/job/noida/x/1"), null);
  assert.equal(siteFromUrl("https://naukri.com.evil.io/job"), null);
  assert.equal(siteFromUrl("local:jds/acme.md"), null);
});

test("a location names every region in it, including Indeed's state codes", () => {
  assert.deepEqual(regionsFromLocation("Bangalore, Gurgaon, India"), ["ncr", "bengaluru"]);
  assert.deepEqual(regionsFromLocation("Remote, KA, India"), ["remote", "bengaluru"]);
  assert.deepEqual(regionsFromLocation("UP, India"), ["ncr"]);
  assert.deepEqual(regionsFromLocation("Pune, India (Hybrid)"), ["mumbai-pune"]);
  assert.deepEqual(regionsFromLocation("Anywhere in the World"), ["remote"]);
  // "Indiana" and a US "TN" are not India regions
  assert.deepEqual(regionsFromLocation("Indianapolis, Indiana"), []);
  assert.deepEqual(regionsFromLocation("Nashville, TN, United States"), []);
  assert.deepEqual(regionsFromLocation(undefined), []);
});

test("the experience band comes from the lowest year a yrs label states", () => {
  assert.equal(minYears("2+"), 2);
  assert.equal(minYears("3-6"), 3);
  assert.equal(minYears("6/8+"), 6);
  assert.equal(minYears("none stated"), null);
  assert.equal(experienceBand("0-1"), "0-2");
  assert.equal(experienceBand("1+ or equivalent"), "0-2");
  assert.equal(experienceBand("4+"), "3-4");
  assert.equal(experienceBand("9+"), "5+");
  assert.equal(experienceBand("unread"), "unknown");
  assert.equal(experienceBand(undefined), "unknown");
});

test("parseInbox keeps the scanner's yrs label on the row", () => {
  const [labelled, bare] = parseInbox(
    "- [ ] https://www.naukri.com/j1 | Acme | Java Developer | Pune, India | posted: 2026-10-31 | yrs: 3-8\n" +
    "- [ ] https://example.com/j2 | Acme | Engineer\n",
  );
  assert.equal(labelled.yrs, "3-8");
  assert.equal(labelled.location, "Pune, India");
  assert.equal(bare.yrs, undefined);
});
