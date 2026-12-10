/* Editorial register. Every geographic entry belongs to one dated source in one case. */
window.caseRegister = [
  {
    id: "villatoros",
    title: "Los Villatoros farm labor case",
    topic: "Labor trafficking",
    reference: "Middle District of Florida · Los Villatoros Harvesting",
    aliases: ["Los Villatoros Harvesting", "Alexander Villatoro Moreno"],
    summary:
      "A farm labor contractor compelled agricultural workers to work across five states. A federal prosecution in Florida documents the scope of the same enterprise.",
    records: [
      {
        date: "2022-12-29",
        stage: "Sentenced",
        publisher: "U.S. Attorney · Middle District of Florida",
        title: "Company owner’s sentencing",
        url: "https://www.justice.gov/usao-mdfl/pr/owner-farm-labor-company-sentenced-118-months-prison-leading-multi-state-conspiracy",
        note: "The district announced a 118-month sentence for the company owner after guilty pleas to racketeering conspiracy and conspiracy to commit forced labor.",
        venue: "FL",
        places: [
          {
            states: ["FL", "GA", "NC", "KY", "IN"],
            role: "Compelled farm work",
            basis: "Court record",
            note: "The sentencing release identifies all five states as places where workers were compelled to work.",
          },
        ],
      },
      {
        date: "2026-03-10",
        stage: "Guilty plea",
        publisher: "U.S. Department of Justice · Public Affairs",
        title: "Co-defendant’s racketeering plea",
        url: "https://www.justice.gov/opa/pr/mexican-national-pleads-guilty-racketeering-conspiracy-involving-forced-labor-mexican",
        note: "Alexander Villatoro Moreno pleaded guilty in Tampa to racketeering conspiracy. DOJ expressly identifies the same contracting company and its co-defendants.",
        venue: "FL",
        places: [],
      },
      {
        date: "2026-06-09",
        stage: "Sentenced",
        publisher: "U.S. Attorney · Middle District of Florida",
        title: "Co-defendant’s sentencing",
        url: "https://www.justice.gov/usao-mdfl/pr/illegal-alien-sentenced-multi-state-racketeering-conspiracy-involving-forced-labor",
        note: "The court imposed a 70-month sentence on Alexander Villatoro Moreno. The release ties the proceeding to the previously sentenced owner and the same five-state operation.",
        venue: "FL",
        places: [],
      },
    ],
  },
  {
    id: "cedar-rapids",
    title: "Georgia–Iowa drug conspiracy",
    topic: "Drug trafficking",
    reference: "Northern District of Iowa · 24-CR-00029-CJW",
    aliases: ["24-CR-00029-CJW", "Manuel Tomas Gaspar"],
    summary:
      "An Iowa sentencing record documents drug transport between Georgia and Iowa and deliveries in Cedar Rapids.",
    records: [
      {
        date: "2025-02-13",
        eventDate: "2025-02-11",
        stage: "Sentenced",
        publisher: "U.S. Attorney · Northern District of Iowa",
        title: "Sentencing and federal case number",
        url: "https://www.justice.gov/usao-ndia/pr/georgia-man-sentenced-distributing-meth-and-heroin",
        note: "After an August 2024 guilty plea, the court imposed 236 months in prison. The district gives the case number and distinguishes the sentencing date from the release date.",
        venue: "IA",
        places: [
          {
            states: ["GA", "IA"],
            role: "Interstate transport",
            basis: "Court record",
            note: "At sentencing, the government described travel between Georgia and Iowa carrying methamphetamine and heroin. Deliveries in Iowa are documented.",
          },
        ],
      },
    ],
  },
  {
    id: "milwaukee",
    title: "Florida–Wisconsin sex trafficking case",
    topic: "Sex trafficking",
    reference: "Eastern District of Wisconsin · McNeil prosecution",
    aliases: ["Bobby McNeil"],
    summary:
      "Trial evidence in Milwaukee documented travel from Florida to Wisconsin. A later sentencing release updates the same prosecution.",
    records: [
      {
        date: "2024-10-28",
        stage: "Convicted",
        publisher: "U.S. Attorney · Eastern District of Wisconsin",
        title: "Trial findings and interstate travel",
        url: "https://www.justice.gov/usao-edwi/pr/federal-judge-finds-milwaukee-man-guilty-sex-trafficking-and-arson",
        note: "A federal judge found the defendant guilty after a bench trial, including on sex trafficking and interstate transportation counts.",
        venue: "WI",
        places: [
          {
            states: ["FL", "WI"],
            role: "Interstate travel",
            basis: "Trial evidence",
            note: "The court heard evidence of travel from Florida back to Wisconsin in connection with commercial sexual exploitation.",
          },
        ],
      },
      {
        date: "2026-08-19",
        eventDate: "2026-08-18",
        stage: "Sentenced",
        publisher: "U.S. Attorney · Eastern District of Wisconsin",
        title: "Wisconsin sentencing update",
        url: "https://www.justice.gov/usao-edwi/pr/milwaukee-man-sentenced-30-years-federal-prison-sex-trafficking-and-arson-offense",
        note: "The district reported a 30-year sentence for Bobby McNeil following the same five-count trial. The earlier verdict supplies the Florida connection.",
        venue: "WI",
        places: [],
      },
    ],
  },
  {
    id: "norwalk",
    title: "Norwalk drug distribution case",
    topic: "Drug trafficking",
    reference: "District of Connecticut · Orjuela and Delacruz prosecution",
    aliases: ["Jose Orjuela", "Kimberly Delacruz"],
    summary:
      "Connecticut records distinguish three supply states and one distribution state in the same conspiracy.",
    records: [
      {
        date: "2026-05-14",
        stage: "Sentenced",
        publisher: "U.S. Attorney · District of Connecticut",
        title: "Sentencing of the organization’s leader",
        url: "https://www.justice.gov/usao-ct/pr/norwalk-drug-trafficker-sentenced-more-15-years-federal-prison",
        note: "The district reported a 188-month sentence for Jose Orjuela in the Norwalk prosecution.",
        venue: "CT",
        places: [],
      },
      {
        date: "2026-05-28",
        stage: "Sentenced",
        publisher: "U.S. Attorney · District of Connecticut",
        title: "Co-defendant’s sentencing and account of the supply states",
        url: "https://www.justice.gov/usao-ct/pr/norwalk-woman-sentenced-prison-role-drug-trafficking-conspiracy",
        note: "The district reported a 30-month sentence for Kimberly Delacruz and linked to Orjuela’s earlier sentencing in the same prosecution.",
        venue: "CT",
        places: [
          {
            states: ["OH", "TX"],
            role: "Cocaine supply",
            basis: "Court record",
            note: "The release identifies Ohio and Texas as distinct sources of cocaine distributed in Connecticut.",
          },
          {
            states: ["NY"],
            role: "Fentanyl and heroin supply",
            basis: "Court record",
            note: "The release identifies New York City as a source of fentanyl and heroin.",
          },
          {
            states: ["CT"],
            role: "Distribution",
            basis: "Court record",
            note: "Court documents and statements place distribution in and around Norwalk.",
          },
        ],
      },
    ],
  },
  {
    id: "burlington",
    title: "New York–Massachusetts cocaine indictment",
    topic: "Drug trafficking",
    reference: "District of Massachusetts · Huang indictment",
    aliases: ["Jianyang Huang"],
    summary:
      "Federal prosecutors alleged a cocaine transfer from New York to Massachusetts. The November release records the charges and the alleged geography.",
    records: [
      {
        date: "2026-11-10",
        stage: "Indicted",
        publisher: "U.S. Attorney · District of Massachusetts",
        title: "Federal indictment announcement",
        url: "https://www.justice.gov/usao-ma/pr/massachusetts-man-indicted-conspiring-distribute-20-kilograms-cocaine",
        note: "The indictment charged conspiracy and possession with intent to distribute. The conduct described in the charging release is an allegation.",
        venue: "MA",
        places: [
          {
            states: ["NY", "MA"],
            role: "Alleged supply and delivery",
            basis: "Charging allegation",
            note: "Prosecutors alleged that cocaine was picked up in New York for delivery in Massachusetts.",
          },
        ],
      },
    ],
  },
  {
    id: "northern-new-england",
    title: "Northern New England distribution case",
    topic: "Drug trafficking",
    reference: "District of Massachusetts · Ventura Amaro plea",
    aliases: ["Nilbel Ventura Amaro"],
    summary:
      "A plea announcement describes drug distribution in Maine and New Hampshire and a related firearms link in Massachusetts.",
    records: [
      {
        date: "2026-09-29",
        stage: "Guilty plea",
        publisher: "U.S. Attorney · District of Massachusetts",
        title: "Drug and firearm conspiracy plea",
        url: "https://www.justice.gov/usao-ma/pr/member-interstate-drug-gun-trafficking-network-pleads-guilty",
        note: "One defendant pleaded guilty to drug and firearm conspiracy charges in Boston.",
        venue: "MA",
        places: [
          {
            states: ["NH", "ME"],
            role: "Drug distribution",
            basis: "Plea record",
            note: "The office identifies New Hampshire and Maine as distribution states.",
          },
          {
            states: ["MA"],
            role: "Related firearm movement",
            basis: "Plea record",
            note: "The same release reports movement of firearms into Massachusetts as part of the case.",
          },
        ],
      },
    ],
  },
  {
    id: "night-drop",
    title: "Georgia prison drug conspiracy",
    topic: "Drug trafficking",
    reference: "Southern District of Georgia · Operation Night Drop",
    aliases: ["Operation Night Drop"],
    summary:
      "A federal case links several Georgia prisons. The cited source places the documented distribution inside one state.",
    records: [
      {
        date: "2026-09-10",
        stage: "Sentenced",
        publisher: "U.S. Attorney · Southern District of Georgia",
        title: "Sentencings in Operation Night Drop",
        url: "https://www.justice.gov/usao-sdga/pr/defendants-sentenced-after-pleading-guilty-georgia-prison-drug-trafficking-conspiracy",
        note: "The district reported sentences in a conspiracy involving drug distribution at several state prisons in Georgia.",
        venue: "GA",
        places: [
          {
            states: ["GA"],
            role: "Drug distribution",
            basis: "Court record",
            note: "The release identifies multiple Georgia institutions connected to the same conspiracy.",
          },
        ],
      },
    ],
  },
];
