string remind_stale_tasks(string portal, string project_id, int threshold_hours)
{
base = "https://projectsapi.zoho.in/restapi/portal/" + portal + "/projects/" + project_id;
posted = 0;
skipped = 0;
// ===== Google Sheet config =====
SHEET_ID = "1cShbrHOUkm1i7LmHfud78p-r60PnLDyWZvYOQ0SkKWc";
// Your Google Sheet ID
SHEET_WORKSHEET_NAME = "logs";
// Your worksheet/tab name
SHEET_CONNECTION = "google_sheet";
// Your Google Sheet connection link name
logRows = List();
// 1) Get all tasks
tasksResp = invokeurl
[
	url :base + "/tasks/"
	type :GET
	connection:"amrit_kumar_chanchal"
];
tasks = ifnull(tasksResp.get("tasks"),List());
for each  t in tasks
{
	task_id = t.get("id");
	task_name = ifnull(t.get("name"),"");
	statusRaw = t.get("status");
	statusName = "";
	try 
	{
		statusName = statusRaw.get("name");
	}
	catch (e)
	{
		if(!isNull(statusRaw))
		{
			statusName = statusRaw.toString();
		}
	}
	if(isNull(task_id) || statusName.toLowerCase() != "open")
	{
		skipped = skipped + 1;
		continue;
	}
	// ----- Get full task details to fetch owner and tags -----
	taskFullDetails = Map();
	try 
	{
		taskDetailsResp = invokeurl
		[
			url :base + "/tasks/" + task_id + "/"
			type :GET
			connection:"amrit_kumar_chanchal"
		];
		if(!isNull(taskDetailsResp.get("tasks")) && taskDetailsResp.get("tasks").size() > 0)
		{
			taskFullDetails = taskDetailsResp.get("tasks").get(0);
		}
		else
		{
			taskFullDetails = t;
		}
	}
	catch (e_detail)
	{
		taskFullDetails = t;
	}
	// 2) Get comments
	commentsResp = invokeurl
	[
		url :base + "/tasks/" + task_id + "/comments/"
		type :GET
		connection:"amrit_kumar_chanchal"
	];
	comments = commentsResp.get("comments");
	if(isNull(comments))
	{
		comments = commentsResp.get("taskcomments");
	}
	if(isNull(comments))
	{
		comments = commentsResp.get("commentlist");
	}
	comments = ifnull(comments,List());
	latest_ms = null;
	for each  c in comments
	{
		c_ms = c.get("created_time_long");
		if(!isNull(c_ms))
		{
			try 
			{
				c_ms = c_ms.toLong();
			}
			catch (e1)
			{
				try 
				{
					c_ms = c_ms.toNumber();
				}
				catch (e2)
				{
					c_ms = null;
				}
			}
		}
		if(isNull(c_ms))
		{
			c_str = c.get("created_time");
			if(!isNull(c_str) && c_str != "")
			{
				dt = c_str.toDateTime();
				c_ms = dt.toLong();
			}
		}
		if(!isNull(c_ms))
		{
			if(isNull(latest_ms) || c_ms > latest_ms)
			{
				latest_ms = c_ms;
			}
		}
	}
	is_stale = false;
	hours_since = null;
	if(isNull(latest_ms))
	{
		is_stale = true;
	}
	else
	{
		latest_num = null;
		try 
		{
			latest_num = latest_ms.toLong();
		}
		catch (e3)
		{
			try 
			{
				latest_num = latest_ms.toNumber();
			}
			catch (e4)
			{
				latest_num = null;
			}
		}
		if(isNull(latest_num))
		{
			is_stale = true;
		}
		else
		{
			now_ms = zoho.currenttime.toLong();
			diff_ms = now_ms - latest_num.toLong();
			hours_since = diff_ms / 3600000;
			if(hours_since >= threshold_hours)
			{
				is_stale = true;
			}
		}
	}
	if(is_stale)
	{
		comment_text = "Please update this task ⏰";
		body = {"content":comment_text};
		postResp = invokeurl
		[
			url :base + "/tasks/" + task_id + "/comments/"
			type :POST
			parameters:body
			connection:"amrit_kumar_chanchal"
		];
		posted = posted + 1;
		// ----- Get Owner Name from full task details -----
		ownerName = "";
		owners = taskFullDetails.get("owners");
		if(!isNull(owners) && owners.size() > 0)
		{
			firstOwner = owners.get(0);
			ownerName = ifnull(firstOwner.get("name"),ifnull(firstOwner.get("display_name"),""));
		}
		else
		{
			ownerObj = taskFullDetails.get("owner");
			if(!isNull(ownerObj))
			{
				ownerName = ifnull(ownerObj.get("name"),ifnull(ownerObj.get("display_name"),""));
			}
		}
		// ----- Get Tags from full task details -----
		tagNameList = List();
		tagsList = taskFullDetails.get("tags");
		if(!isNull(tagsList))
		{
			for each  tagObj in tagsList
			{
				tagName = tagObj.get("name");
				if(!isNull(tagName))
				{
					tagNameList.add(tagName);
				}
			}
		}
		tagString = tagNameList.toString();
		// ----- Build the log row (Portal, Project ID, Task ID removed) -----
		row = Map();
		row.put("Timestamp",zoho.currenttime.toString("yyyy-MM-dd HH:mm:ss"));
		row.put("Task Name",task_name);
		row.put("Owner",ownerName);
		row.put("Tag",tagString);
		row.put("Hours Since Last Comment",ifnull(hours_since,-1));
		row.put("Comment Posted",comment_text);
		row.put("Task URL","https://projects.zoho.in/portal/" + portal + "/#taskdetail/" + project_id + "/" + task_id);
		logRows.add(row);
	}
	else
	{
		skipped = skipped + 1;
	}
}
// 3) Bulk insert logs to GOOGLE SHEETS
if(logRows.size() > 0)
{
	// ----- Define the Header Row (3 fields removed) -----
	headerList = List();
	headerList.add("Timestamp");
	headerList.add("Task Name");
	headerList.add("Owner");
	headerList.add("Tag");
	headerList.add("Hours Since Last Comment");
	headerList.add("Comment Posted");
	headerList.add("Task URL");
	// ----- Convert Maps to Lists (3 fields removed) -----
	dataValuesList = List();
	for each  rowMap in logRows
	{
		rowList = List();
		rowList.add(rowMap.get("Timestamp"));
		rowList.add(rowMap.get("Task Name"));
		rowList.add(rowMap.get("Owner"));
		rowList.add(rowMap.get("Tag"));
		rowList.add(rowMap.get("Hours Since Last Comment"));
		rowList.add(rowMap.get("Comment Posted"));
		rowList.add(rowMap.get("Task URL"));
		dataValuesList.add(rowList);
	}
	// ----- Check if sheet is empty to decide whether to add headers -----
	// 1. Check for existing data by reading column A
	get_url = "https://sheets.googleapis.com/v4/spreadsheets/" + SHEET_ID + "/values/" + SHEET_WORKSHEET_NAME + "!A:A";
	getResp = invokeurl
	[
		url :get_url
		type :GET
		connection:"google_sheet"
	];
	existing_values = ifnull(getResp.get("values"),List());
	last_row = existing_values.size();
	// 2. Prepare the final list of values to write
	finalPayloadValues = List();
	targetRange = "";
	if(last_row == 0)
	{
		// SHEET IS EMPTY: Add headers AND data, start at A1
		finalPayloadValues.add(headerList);
		finalPayloadValues.addAll(dataValuesList);
		targetRange = SHEET_WORKSHEET_NAME + "!A1";
	}
	else
	{
		// SHEET HAS DATA: Add ONLY data, start after the last row
		finalPayloadValues.addAll(dataValuesList);
		targetRange = SHEET_WORKSHEET_NAME + "!A" + (last_row + 1);
	}
	// 3. Send data to Google Sheet using the UPDATE (PUT) method
	api_url = "https://sheets.googleapis.com/v4/spreadsheets/" + SHEET_ID + "/values/" + targetRange + "?valueInputOption=USER_ENTERED";
	api_body = Map();
	api_body.put("values",finalPayloadValues);
	sheetResp = invokeurl
	[
		url :api_url
		type :PUT
		parameters:api_body.toString()
		connection:"google_sheet"
	];
}
return "Posted: " + posted + ", Skipped: " + skipped;
}
